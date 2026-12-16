import logging
import os
import unicodedata
from pathlib import Path

from pypdf import PdfReader

logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", str(Path(__file__).parent.parent / "data")))


def load_pdf_file(pdf_path: str | Path, source_name: str | None = None) -> list[dict]:
    """Read one PDF file and return one record per non-empty page."""
    path = Path(pdf_path)
    name = source_name or path.name
    pages = []
    reader = PdfReader(path)
    for page_number, page in enumerate(reader.pages, start=1):
        text = unicodedata.normalize("NFKC", page.extract_text() or "")
        if text.strip():
            pages.append({
                "source": name,
                "page": page_number,
                "text": text,
            })
    logger.info("Loaded %d non-empty pages from %s", len(pages), name)
    return pages


def load_pdfs(folder: str | Path = DATA_DIR) -> list[dict]:
    """Read every PDF in the folder and return one record per page."""
    pages = []
    for pdf_path in sorted(Path(folder).glob("*.pdf")):
        pages.extend(load_pdf_file(pdf_path))
    return pages


if __name__ == "__main__":
    pages = load_pdfs()
    print(f"Loaded {len(pages)} pages from {DATA_DIR}")
    if pages:
        first = pages[0]
        print(f"\nFirst page: {first['source']} (page {first['page']})")
        print(first["text"][:500])
