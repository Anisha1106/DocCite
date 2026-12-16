import logging
import os
from threading import Lock

import numpy as np
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

load_dotenv()

logger = logging.getLogger(__name__)

_pool: ConnectionPool | None = None
_pool_lock = Lock()


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://rag:rag@localhost:5435/rag")


def create_table(conn: psycopg.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id BIGSERIAL PRIMARY KEY,
            source TEXT NOT NULL,
            page INT NOT NULL,
            content TEXT NOT NULL,
            embedding VECTOR(384) NOT NULL
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS chunks_fts_idx
        ON chunks USING GIN (to_tsvector('english', content))
    """)
    conn.commit()


def init_db() -> ConnectionPool:
    """Create the vector extension, schema, and connection pool once."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                db_url = get_database_url()
                with psycopg.connect(db_url) as conn:
                    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                    register_vector(conn)
                    create_table(conn)
                _pool = ConnectionPool(
                    db_url,
                    min_size=1,
                    max_size=10,
                    configure=register_vector,
                    open=True,
                )
                logger.info("Database pool initialized")
    return _pool


def get_connection():
    """Borrow a configured connection from the pool as a context manager."""
    return init_db().connection()


def close_db() -> None:
    """Close the database connection pool."""
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None
            logger.info("Database pool closed")


def save_chunks(conn: psycopg.Connection, chunks: list[dict], vectors: list[list[float]]) -> None:
    if not chunks:
        return

    sources = sorted({c["source"] for c in chunks})
    conn.execute("DELETE FROM chunks WHERE source = ANY(%s)", (sources,))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (source, page, content, embedding) VALUES (%s, %s, %s, %s)",
            [
                (c["source"], c["page"], c["text"], np.array(v))
                for c, v in zip(chunks, vectors)
            ],
        )
    conn.commit()


def list_documents(conn: psycopg.Connection) -> list[dict]:
    """Return each indexed document with its page and chunk counts."""
    rows = conn.execute(
        """
        SELECT source, COUNT(*) AS chunks, COUNT(DISTINCT page) AS pages
        FROM chunks
        GROUP BY source
        ORDER BY source
        """
    ).fetchall()
    return [
        {"source": r[0], "chunks": int(r[1]), "pages": int(r[2])}
        for r in rows
    ]


def delete_document(conn: psycopg.Connection, source: str) -> int:
    """Delete all chunks for one document and return how many rows were removed."""
    cur = conn.execute("DELETE FROM chunks WHERE source = %s", (source,))
    conn.commit()
    return cur.rowcount


if __name__ == "__main__":
    from chunk import chunk_pages
    from embed import embed_texts
    from load import load_pdfs

    chunks = chunk_pages(load_pdfs())
    vectors = embed_texts([c["text"] for c in chunks], show_progress_bar=True)

    init_db()
    with get_connection() as conn:
        save_chunks(conn, chunks, vectors)
        count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        print(f"Stored {count} chunks in the database")
    close_db()
