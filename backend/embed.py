from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
_model = None


def get_model() -> SentenceTransformer:
    """Load the model once and reuse it."""
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into a list of vectors."""
    vectors = get_model().encode(texts, normalize_embeddings=True, show_progress_bar=True)
    return vectors.tolist()


if __name__ == "__main__":
    from load import load_pdfs
    from chunk import chunk_pages

    chunks = chunk_pages(load_pdfs())
    vectors = embed_texts([c["text"] for c in chunks])
    print(f"Embedded {len(vectors)} chunks")
    print(f"Each vector has {len(vectors[0])} numbers")
    print(f"First 5 numbers: {vectors[0][:5]}")