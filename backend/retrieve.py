import os

import numpy as np
from dotenv import load_dotenv

from embed import embed_texts
from store import get_connection

load_dotenv()

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
DEFAULT_TOP_K = int(os.getenv("TOP_K", "3"))
RRF_K = 60


def _query_vector(question: str) -> np.ndarray:
    query_vector = np.array(embed_texts([QUERY_PREFIX + question], show_progress_bar=False)[0])
    return query_vector


def _format_rows(rows: list[tuple]) -> list[dict]:
    return [
        {"source": r[0], "page": r[1], "text": r[2], "similarity": float(r[3])}
        for r in rows
    ]


def vector_search(question: str, top_k: int = DEFAULT_TOP_K) -> list[dict]:
    """Return the top chunks ranked only by vector distance."""
    query_vector = _query_vector(question)
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT source, page, content, 1 - (embedding <=> %s) AS similarity
            FROM chunks
            ORDER BY embedding <=> %s
            LIMIT %s
            """,
            (query_vector, query_vector, top_k),
        ).fetchall()
    return _format_rows(rows)


def hybrid_search(question: str, top_k: int = DEFAULT_TOP_K) -> list[dict]:
    """Rank chunks with vector search and PostgreSQL full-text search."""
    query_vector = _query_vector(question)
    candidate_k = max(top_k * 4, 20)

    with get_connection() as conn:
        rows = conn.execute(
            """
            WITH vector_hits AS (
                SELECT id,
                       ROW_NUMBER() OVER (ORDER BY embedding <=> %s) AS rank
                FROM chunks
                ORDER BY embedding <=> %s
                LIMIT %s
            ),
            fts_query AS (
                SELECT NULLIF(
                    replace(plainto_tsquery('english', %s)::text, ' & ', ' | '),
                    ''
                )::tsquery AS q
            ),
            fts_hits AS (
                SELECT c.id,
                       ROW_NUMBER() OVER (
                           ORDER BY ts_rank_cd(to_tsvector('english', c.content), fq.q) DESC
                       ) AS rank
                FROM chunks c, fts_query fq
                WHERE fq.q IS NOT NULL
                  AND to_tsvector('english', c.content) @@ fq.q
                ORDER BY ts_rank_cd(to_tsvector('english', c.content), fq.q) DESC
                LIMIT %s
            ),
            combined AS (
                SELECT COALESCE(v.id, f.id) AS id,
                       COALESCE(1.0 / (%s + v.rank), 0.0)
                         + COALESCE(1.0 / (%s + f.rank), 0.0) AS rrf_score
                FROM vector_hits v
                FULL OUTER JOIN fts_hits f ON v.id = f.id
            )
            SELECT c.source,
                   c.page,
                   c.content,
                   1 - (c.embedding <=> %s) AS similarity
            FROM combined
            JOIN chunks c ON c.id = combined.id
            ORDER BY combined.rrf_score DESC, similarity DESC
            LIMIT %s
            """,
            (
                query_vector,
                query_vector,
                candidate_k,
                question,
                candidate_k,
                RRF_K,
                RRF_K,
                query_vector,
                top_k,
            ),
        ).fetchall()

    return _format_rows(rows)


def search(question: str, top_k: int = DEFAULT_TOP_K) -> list[dict]:
    """Return the best chunks using the configured hybrid retrieval approach."""
    return hybrid_search(question, top_k=top_k)


if __name__ == "__main__":
    question = input("Question: ")
    for i, result in enumerate(search(question), start=1):
        print(f"\n[{i}] {result['source']} page {result['page']} "
              f"(similarity {result['similarity']:.3f})")
        print(result["text"][:300])
