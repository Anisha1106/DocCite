from threading import Thread
from typing import Iterator

from transformers import TextIteratorStreamer, pipeline

from retrieve import search

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
_generator = None

SYSTEM_PROMPT = """You answer questions using only the provided context.
Rules:
- If the context does not contain the answer, say "I could not find this in the documents."
- Do not use outside knowledge.
- After each fact, cite the source number in brackets, like [1]."""


def get_generator():
    """Load the model once and reuse it."""
    global _generator
    if _generator is None:
        _generator = pipeline("text-generation", model=MODEL)
    return _generator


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
    results = search(question, top_k=3)
    output = get_generator()(
        build_messages(question, results), max_new_tokens=300, do_sample=False
    )
    return output[0]["generated_text"][-1]["content"], results


def ask_stream(question: str) -> Iterator[dict]:
    """Yield the sources first, then the answer piece by piece."""
    results = search(question, top_k=3)
    yield {"type": "sources", "sources": results}

    generator = get_generator()
    streamer = TextIteratorStreamer(
        generator.tokenizer, skip_prompt=True, skip_special_tokens=True
    )
    thread = Thread(
        target=generator,
        args=(build_messages(question, results),),
        kwargs={"max_new_tokens": 300, "do_sample": False, "streamer": streamer},
    )
    thread.start()

    for text in streamer:
        if text:
            yield {"type": "token", "text": text}

    thread.join()
    yield {"type": "done"}


if __name__ == "__main__":
    while True:
        question = input("\nQuestion (or 'exit'): ").strip()
        if question.lower() in ("exit", "quit", ""):
            break
        for event in ask_stream(question):
            if event["type"] == "token":
                print(event["text"], end="", flush=True)
        print()