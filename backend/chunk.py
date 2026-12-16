import os

from dotenv import load_dotenv

from load import load_pdfs

load_dotenv()

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "250"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "40"))


def chunk_pages(
    pages: list[dict],
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[dict]:
    """Split each page into overlapping chunks of about chunk_size words."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    chunks = []
    for page in pages:
        words = page["text"].split()
        start = 0
        while start < len(words):
            piece = words[start:start + chunk_size]
            chunks.append({
                "source": page["source"],
                "page": page["page"],
                "text": " ".join(piece),
            })
            if start + chunk_size >= len(words):
                break
            start += chunk_size - overlap
    return chunks


if __name__ == "__main__":
    chunks = chunk_pages(load_pdfs())
    print(f"Created {len(chunks)} chunks")
    if chunks:
        print(f"\nExample chunk from {chunks[0]['source']} page {chunks[0]['page']}:")
        print(chunks[0]["text"])
