import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import re

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator

from ask import ask, ask_stream
from chunk import chunk_pages
from embed import embed_texts
from load import DATA_DIR, load_pdf_file
from store import (
    close_db,
    delete_document,
    get_connection,
    init_db,
    list_documents,
    save_chunks,
)

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
MAX_QUESTION_LENGTH = int(os.getenv("MAX_QUESTION_LENGTH", "1000"))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_PDF_TYPES = {"", "application/pdf", "application/x-pdf", "application/octet-stream"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield
    close_db()


app = FastAPI(title="DocCite API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be empty.")
        if len(cleaned) > MAX_QUESTION_LENGTH:
            raise ValueError(f"Question must be {MAX_QUESTION_LENGTH} characters or fewer.")
        return cleaned


class Source(BaseModel):
    source: str
    page: int
    text: str
    similarity: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


class DocumentInfo(BaseModel):
    source: str
    pages: int
    chunks: int


class DocumentListResponse(BaseModel):
    documents: list[DocumentInfo]


def sanitize_filename(filename: str) -> str:
    """Return a safe PDF filename without directory components or special characters."""
    name = Path(filename or "").name.strip()
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._-")
    if not stem:
        stem = "document"
    return f"{stem[:100]}.pdf"


async def read_pdf_upload(file: UploadFile) -> bytes:
    """Read an uploaded PDF while enforcing size and header checks."""
    chunks = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds the {MAX_UPLOAD_MB} MB size limit.",
            )
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="File is not a valid PDF.")
    return data


def index_pdf_file(pdf_path: Path, source_name: str) -> tuple[int, int]:
    """Extract, chunk, embed, and store one PDF file."""
    try:
        pages = load_pdf_file(pdf_path, source_name=source_name)
    except Exception as exc:
        logger.warning("Failed to parse PDF %s: %s", source_name, exc)
        raise HTTPException(status_code=400, detail="Could not read PDF file.") from exc

    if not pages:
        raise HTTPException(status_code=400, detail="This PDF contains no extractable text.")

    chunks = chunk_pages(pages)
    vectors = embed_texts([c["text"] for c in chunks], show_progress_bar=False)
    with get_connection() as conn:
        save_chunks(conn, chunks, vectors)
    return len(pages), len(chunks)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/documents", response_model=DocumentListResponse)
def get_documents() -> DocumentListResponse:
    with get_connection() as conn:
        docs = list_documents(conn)
    return DocumentListResponse(documents=docs)


@app.post("/api/documents", response_model=DocumentInfo, status_code=201)
async def upload_document(file: UploadFile = File(...)) -> DocumentInfo:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_PDF_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    safe_name = sanitize_filename(file.filename or "")
    data = await read_pdf_upload(file)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest_path = DATA_DIR / safe_name
    dest_path.write_bytes(data)

    try:
        page_count, chunk_count = await asyncio.to_thread(index_pdf_file, dest_path, safe_name)
    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        logger.exception("Failed to index PDF %s", safe_name)
        raise HTTPException(status_code=500, detail="Failed to index the PDF.") from exc

    logger.info("Indexed %s (%d pages, %d chunks)", safe_name, page_count, chunk_count)
    return DocumentInfo(source=safe_name, pages=page_count, chunks=chunk_count)


@app.delete("/api/documents/{source}")
def remove_document(source: str) -> dict:
    if not source or Path(source).name != source or source in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid document name.")

    with get_connection() as conn:
        deleted = delete_document(conn, source)
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Document not found.")

    pdf_path = DATA_DIR / source
    if pdf_path.is_file():
        pdf_path.unlink()

    logger.info("Deleted document %s (%d chunks)", source, deleted)
    return {"deleted": source, "chunks": deleted}


@app.post("/api/ask", response_model=AskResponse)
def ask_question(request: AskRequest) -> AskResponse:
    logger.info("Answering question (%d chars)", len(request.question))
    answer, results = ask(request.question)
    return AskResponse(answer=answer, sources=results)


@app.post("/api/ask/stream")
def ask_question_stream(request: AskRequest) -> StreamingResponse:
    logger.info("Streaming answer for question (%d chars)", len(request.question))

    def lines():
        try:
            for event in ask_stream(request.question):
                yield json.dumps(event) + "\n"
        except Exception:
            logger.exception("Unexpected error in stream generator")
            yield json.dumps({
                "type": "error",
                "message": "Server error while generating the answer.",
            }) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")
