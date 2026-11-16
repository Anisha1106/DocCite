from transformers import pipeline

from retrieve import search

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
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


def ask(question: str) -> tuple[str, list[dict]]:
    results = search(question, top_k=3)
    user_prompt = f"Context:\n{build_context(results)}\n\nQuestion: {question}"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    output = get_generator()(messages, max_new_tokens=300, do_sample=False)
    return output[0]["generated_text"][-1]["content"], results


if __name__ == "__main__":
    while True:
        question = input("\nQuestion (or 'exit'): ").strip()
        if question.lower() in ("exit", "quit", ""):
            break
        answer, results = ask(question)
        print(f"\n{answer}\n\nSources:")
        for i, r in enumerate(results, start=1):
            print(f"  [{i}] {r['source']}, page {r['page']}")