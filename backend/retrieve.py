import numpy as np

from embed import embed_texts
from store import get_connection

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def search(question: str, top_k: int = 5) -> list[dict]:
    """Return the top_k chunks closest in meaning to the question."""
    query_vector = np.array(embed_texts([QUERY_PREFIX + question])[0])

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

    return [
        {"source": r[0], "page": r[1], "text": r[2], "similarity": float(r[3])}
        for r in rows
    ]


if __name__ == "__main__":
    question = input("Question: ")
    for i, result in enumerate(search(question), start=1):
        print(f"\n[{i}] {result['source']} page {result['page']} "
              f"(similarity {result['similarity']:.3f})")
        print(result["text"][:300])