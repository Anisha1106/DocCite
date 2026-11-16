from load import load_pdfs


def chunk_pages(pages: list[dict], chunk_size: int = 250, overlap: int = 40) -> list[dict]:
    """Split each page into overlapping chunks of about chunk_size words."""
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
    print(f"\nExample chunk from {chunks[0]['source']} page {chunks[0]['page']}:")
    print(chunks[0]["text"])