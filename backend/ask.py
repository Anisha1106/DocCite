import logging
import os
from threading import Lock, Thread
from typing import Iterator

from dotenv import load_dotenv
from transformers import TextIteratorStreamer, pipeline

from retrieve import search

load_dotenv()

logger = logging.getLogger(__name__)

MODEL = os.getenv("LLM_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
TOP_K = int(os.getenv("TOP_K", "3"))
MIN_SIMILARITY = float(os.getenv("MIN_SIMILARITY", "0.35"))
MAX_NEW_TOKENS = int(os.getenv("MAX_NEW_TOKENS", "300"))

NO_DOCS_MESSAGE = "No documents are indexed yet. Please add a PDF first."
NOT_FOUND_MESSAGE = "I could not find this in the documents."

_generator = None
_generator_lock = Lock()

SYSTEM_PROMPT = """You answer questions using only the provided context.
Rules:
- If the context does not contain the answer, say "I could not find this in the documents."
- Do not use outside knowledge.
- After each fact, cite the source number in brackets, like [1]."""


def get_generator():
    """Load the model once and reuse it safely across threads."""
    global _generator
    if _model := _generator:
        return _model
    with _generator_lock:
        if _generator is None:
            logger.info("Loading language model: %s", MODEL)
            _generator = pipeline("text-generation", model=MODEL)
    return _generator


def filter_relevant(results: list[dict], min_similarity: float = MIN_SIMILARITY) -> list[dict]:
    """Keep only retrieved chunks whose similarity meets the threshold."""
    return [r for r in results if r["similarity"] >= min_similarity]


def build_context(results: list[dict]) -> str:
    """Format the retrieved chunks as a numbered list for the prompt."""
    parts = []
    for i, r in enumerate(results, start=1):
        parts.append(f"[{i}] ({r['source']}, page {r['page']})\n{r['text']}")
    return "\n\n".join(parts)


def build_messages(question: str, results: list[dict]) -> list[dict]:
    user_prompt = f"Context:\n{build_context(results)}\n\nQuestion: {question}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def ask(question: str) -> tuple[str, list[dict]]:
    """Return the complete answer and its sources."""
    results = search(question, top_k=TOP_K)
    if not results:
        return NO_DOCS_MESSAGE, []

    relevant = filter_relevant(results)
    if not relevant:
        return NOT_FOUND_MESSAGE, []

    output = get_generator()(
        build_messages(question, relevant),
        max_new_tokens=MAX_NEW_TOKENS,
        do_sample=False,
    )
    return output[0]["generated_text"][-1]["content"], relevant


def ask_stream(question: str) -> Iterator[dict]:
    """Yield the sources first, then the answer piece by piece."""
    try:
        results = search(question, top_k=TOP_K)
    except Exception:
        logger.exception("Document retrieval failed")
        yield {"type": "error", "message": "Failed to search documents. Please try again."}
        return

    if not results:
        yield {"type": "sources", "sources": []}
        yield {"type": "token", "text": NO_DOCS_MESSAGE}
        yield {"type": "done"}
        return

    relevant = filter_relevant(results)
    if not relevant:
        yield {"type": "sources", "sources": []}
        yield {"type": "token", "text": NOT_FOUND_MESSAGE}
        yield {"type": "done"}
        return

    yield {"type": "sources", "sources": relevant}

    try:
        generator = get_generator()
    except Exception:
        logger.exception("Failed to load language model")
        yield {"type": "error", "message": "Failed to load the language model."}
        return

    streamer = TextIteratorStreamer(
        generator.tokenizer, skip_prompt=True, skip_special_tokens=True
    )
    generation_error: list[Exception] = []

    def run_generation() -> None:
        try:
            generator(
                build_messages(question, relevant),
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,
                streamer=streamer,
            )
        except Exception as exc:
            logger.exception("Error during answer generation")
            generation_error.append(exc)
            streamer.end()

    thread = Thread(target=run_generation, daemon=True)
    thread.start()

    for text in streamer:
        if text:
            yield {"type": "token", "text": text}

    thread.join()
    if generation_error:
        yield {"type": "error", "message": "Failed to generate an answer. Please try again."}
        return

    yield {"type": "done"}


if __name__ == "__main__":
    while True:
        question = input("\nQuestion (or 'exit'): ").strip()
        if question.lower() in ("exit", "quit", ""):
            break
        for event in ask_stream(question):
            if event["type"] == "token":
                print(event["text"], end="", flush=True)
            elif event["type"] == "error":
                print(f"\nError: {event['message']}")
        print()
