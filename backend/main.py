from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
from fastapi.responses import StreamingResponse


from ask import ask, ask_stream
app = FastAPI(title="RAG Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str


class Source(BaseModel):
    source: str
    page: int
    text: str
    similarity: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/ask", response_model=AskResponse)
def ask_question(request: AskRequest) -> AskResponse:
    answer, results = ask(request.question)
    return AskResponse(answer=answer, sources=results)

@app.post("/api/ask/stream")
def ask_question_stream(request: AskRequest) -> StreamingResponse:
    def lines():
        for event in ask_stream(request.question):
            yield json.dumps(event) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")