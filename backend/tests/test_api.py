import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ask as ask_mod
import main


class DummyConn:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def make_client(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(main, "close_db", lambda: None)
    return TestClient(main.app)


def test_health(monkeypatch):
    with make_client(monkeypatch) as client:
        res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_ask_validation(monkeypatch):
    with make_client(monkeypatch) as client:
        assert client.post("/api/ask", json={"question": "   "}).status_code == 422
        assert client.post("/api/ask", json={"question": "x" * 1001}).status_code == 422


def test_ask_empty_db_skips_llm(monkeypatch):
    monkeypatch.setattr(ask_mod, "search", lambda q, top_k=3: [])
    monkeypatch.setattr(
        ask_mod,
        "get_generator",
        lambda: (_ for _ in ()).throw(AssertionError("LLM should not be called")),
    )

    with make_client(monkeypatch) as client:
        res = client.post("/api/ask", json={"question": "Anything?"})

    assert res.status_code == 200
    assert res.json() == {"answer": ask_mod.NO_DOCS_MESSAGE, "sources": []}


def test_ask_weak_matches_skip_llm(monkeypatch):
    monkeypatch.setattr(
        ask_mod,
        "search",
        lambda q, top_k=3: [{"source": "a.pdf", "page": 1, "text": "irrelevant", "similarity": 0.1}],
    )
    monkeypatch.setattr(
        ask_mod,
        "get_generator",
        lambda: (_ for _ in ()).throw(AssertionError("LLM should not be called")),
    )

    with make_client(monkeypatch) as client:
        res = client.post("/api/ask", json={"question": "Unrelated?"})

    assert res.status_code == 200
    assert res.json() == {"answer": ask_mod.NOT_FOUND_MESSAGE, "sources": []}


def test_ask_with_mocked_model(monkeypatch):
    chunks = [{"source": "a.pdf", "page": 4, "text": "16 days of leave.", "similarity": 0.85}]
    monkeypatch.setattr(ask_mod, "search", lambda q, top_k=3: chunks)
    monkeypatch.setattr(
        ask_mod,
        "get_generator",
        lambda: (lambda messages, **kwargs: [{"generated_text": [{"content": "16 days [1]."}]}]),
    )

    with make_client(monkeypatch) as client:
        res = client.post("/api/ask", json={"question": "How much leave?"})

    assert res.status_code == 200
    assert res.json() == {"answer": "16 days [1].", "sources": chunks}


def test_ask_stream_error_event(monkeypatch):
    class DummyTokenizer:
        def decode(self, *args, **kwargs):
            return ""

    def bad_generator(*args, **kwargs):
        raise RuntimeError("generation failed")

    bad_generator.tokenizer = DummyTokenizer()

    chunks = [{"source": "a.pdf", "page": 1, "text": "Some text", "similarity": 0.9}]
    monkeypatch.setattr(ask_mod, "search", lambda q, top_k=3: chunks)
    monkeypatch.setattr(ask_mod, "get_generator", lambda: bad_generator)

    with make_client(monkeypatch) as client:
        res = client.post("/api/ask/stream", json={"question": "Explain this"})

    events = [json.loads(line) for line in res.text.strip().splitlines()]
    assert events[0] == {"type": "sources", "sources": chunks}
    assert events[-1]["type"] == "error"


def test_documents_list_upload_and_delete(monkeypatch, tmp_path):
    docs_store = {}
    monkeypatch.setattr(main, "DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "get_connection", lambda: DummyConn())
    monkeypatch.setattr(
        main,
        "list_documents",
        lambda conn: list(docs_store.values()),
    )
    monkeypatch.setattr(
        main,
        "load_pdf_file",
        lambda path, source_name=None: [{"source": source_name, "page": 1, "text": "Sample text"}],
    )
    monkeypatch.setattr(main, "embed_texts", lambda texts, show_progress_bar=False: [[0.1] * 384])

    def fake_save(conn, chunks, vectors):
        src = chunks[0]["source"]
        docs_store[src] = {"source": src, "pages": 1, "chunks": len(chunks)}

    def fake_delete(conn, source):
        return docs_store.pop(source, {}).get("chunks", 0)

    monkeypatch.setattr(main, "save_chunks", fake_save)
    monkeypatch.setattr(main, "delete_document", fake_delete)

    with make_client(monkeypatch) as client:
        # Upload invalid file
        bad = client.post("/api/documents", files={"file": ("note.txt", b"hi", "text/plain")})
        assert bad.status_code == 400

        # Upload valid PDF
        ok = client.post(
            "/api/documents",
            files={"file": ("../My Guide!.pdf", b"%PDF-1.4\nbody", "application/pdf")},
        )
        assert ok.status_code == 201
        assert ok.json() == {"source": "My_Guide.pdf", "pages": 1, "chunks": 1}

        # List
        listed = client.get("/api/documents")
        assert listed.status_code == 200
        assert listed.json() == {"documents": [{"source": "My_Guide.pdf", "pages": 1, "chunks": 1}]}

        # Delete
        deleted = client.delete("/api/documents/My_Guide.pdf")
        assert deleted.status_code == 200
        assert deleted.json() == {"deleted": "My_Guide.pdf", "chunks": 1}

        missing = client.delete("/api/documents/My_Guide.pdf")
        assert missing.status_code == 404
