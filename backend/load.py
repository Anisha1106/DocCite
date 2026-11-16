import unicodedata
from pathlib import Path

from pypdf import PdfReader

DATA_DIR = Path(__file__).parent.parent / "data"


def load_pdfs(folder: str | Path = DATA_DIR) -> list[dict]:
    """Read every PDF in the folder and return one record per page."""
    pages = []
    for pdf_path in sorted(Path(folder).glob("*.pdf")):
        reader = PdfReader(pdf_path)
        for page_number, page in enumerate(reader.pages, start=1):
            text = unicodedata.normalize("NFKC", page.extract_text() or "")
            if text.strip():
                pages.append({
                    "source": pdf_path.name,
                    "page": page_number,
                    "text": text,
                })
    return pages


if __name__ == "__main__":
    pages = load_pdfs()
    print(f"Loaded {len(pages)} pages from {DATA_DIR}")
    if pages:
        first = pages[0]
        print(f"\nFirst page: {first['source']} (page {first['page']})")
        print(first["text"][:500])