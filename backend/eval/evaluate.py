"""Compare vector-only and hybrid retrieval on the sample handbook."""

import json
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from chunk import chunk_pages
from embed import embed_texts
from load import load_pdf_file
import retrieve
from store import close_db, delete_document, get_connection, init_db, save_chunks


EVAL_DIR = Path(__file__).resolve().parent
SAMPLE_PDF = EVAL_DIR / "sample_handbook.pdf"
QUESTIONS_FILE = EVAL_DIR / "questions.json"
EVAL_SOURCE = "__eval_sample_handbook__.pdf"


def score_results(search_fn, questions: list[dict], top_k: int) -> dict:
    """Calculate Hit Rate@k and Mean Reciprocal Rank for one search method."""
    hits = 0
    reciprocal_ranks = []
    details = []

    for item in questions:
        results = search_fn(item["question"], top_k=top_k)
        returned_pages = [
            result["page"] for result in results if result["source"] == EVAL_SOURCE
        ]

        rank = next(
            (index for index, page in enumerate(returned_pages, start=1)
             if page == item["expected_page"]),
            None,
        )
        hits += rank is not None
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        details.append({
            "question": item["question"],
            "expected_page": item["expected_page"],
            "returned_pages": returned_pages,
            "rank": rank,
        })

    count = len(questions)
    return {
        "hit_rate_at_3": hits / count,
        "mrr": sum(reciprocal_ranks) / count,
        "details": details,
    }


def evaluate(top_k: int = 3) -> dict:
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    pages = load_pdf_file(SAMPLE_PDF, source_name=EVAL_SOURCE)
    chunks = chunk_pages(pages)
    vectors = embed_texts([chunk["text"] for chunk in chunks], show_progress_bar=False)

    init_db()
    try:
        with get_connection() as conn:
            save_chunks(conn, chunks, vectors)

        return {
            "question_count": len(questions),
            "sample_pdf": SAMPLE_PDF.name,
            "vector": score_results(retrieve.vector_search, questions, top_k),
            "hybrid": score_results(retrieve.hybrid_search, questions, top_k),
        }
    finally:
        with get_connection() as conn:
            delete_document(conn, EVAL_SOURCE)
        close_db()


if __name__ == "__main__":
    results = evaluate(top_k=3)
    print(f"Evaluated {results['question_count']} questions on {results['sample_pdf']}")
    for method in ("vector", "hybrid"):
        score = results[method]
        hits = round(score["hit_rate_at_3"] * results["question_count"])
        print(
            f"{method.title():6} Hit Rate@3: {score['hit_rate_at_3']:.3f} "
            f"({hits}/{results['question_count']})  MRR@3: {score['mrr']:.3f}"
        )

    misses = [item for item in results["hybrid"]["details"] if item["rank"] is None]
    if misses:
        print("\nHybrid misses:")
        for item in misses:
            print(
                f"  Expected p.{item['expected_page']}, got "
                f"{item['returned_pages']}: {item['question']}"
            )
