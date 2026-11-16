import os

import numpy as np
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

load_dotenv()


def get_connection() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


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
    conn.commit()


def save_chunks(conn: psycopg.Connection, chunks: list[dict], vectors: list[list[float]]) -> None:
    conn.execute("TRUNCATE chunks")
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (source, page, content, embedding) VALUES (%s, %s, %s, %s)",
            [
                (c["source"], c["page"], c["text"], np.array(v))
                for c, v in zip(chunks, vectors)
            ],
        )
    conn.commit()


if __name__ == "__main__":
    from load import load_pdfs
    from chunk import chunk_pages
    from embed import embed_texts

    chunks = chunk_pages(load_pdfs())
    vectors = embed_texts([c["text"] for c in chunks])

    with get_connection() as conn:
        create_table(conn)
        save_chunks(conn, chunks, vectors)
        count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        print(f"Stored {count} chunks in the database")