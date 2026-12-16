import logging
import os
from threading import Lock

from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()

logger = logging.getLogger(__name__)

MODEL_NAME = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
_model = None
_model_lock = Lock()


def get_model() -> SentenceTransformer:
    """Load the model once and reuse it safely across threads."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                logger.info("Loading embedding model: %s", MODEL_NAME)
                _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed_texts(texts: list[str], show_progress_bar: bool = False) -> list[list[float]]:
    """Turn a list of texts into a list of normalized vectors."""
    if not texts:
        return []
    vectors = get_model().encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=show_progress_bar,
    )
    return vectors.tolist()


if __name__ == "__main__":
    from chunk import chunk_pages
    from load import load_pdfs

    chunks = chunk_pages(load_pdfs())
    vectors = embed_texts([c["text"] for c in chunks], show_progress_bar=True)
    print(f"Embedded {len(vectors)} chunks")
    if vectors:
        print(f"Each vector has {len(vectors[0])} numbers")
        print(f"First 5 numbers: {vectors[0][:5]}")
