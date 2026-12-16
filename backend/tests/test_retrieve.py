import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import retrieve


class DummyResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class DummyConnection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params):
        self.calls.append((query, params))
        return DummyResult(self.rows)


def test_search_returns_formatted_results(monkeypatch):
    fake_conn = DummyConnection([
        ("guide.pdf", 2, "Leave policy text", 0.87),
        ("guide.pdf", 5, "Holiday schedule", 0.64),
    ])
    embed_calls = []

    def fake_embed(texts, show_progress_bar=False):
        embed_calls.append((texts, show_progress_bar))
        return [[0.1, 0.2, 0.3]]

    monkeypatch.setattr(retrieve, "embed_texts", fake_embed)
    monkeypatch.setattr(retrieve, "get_connection", lambda: fake_conn)

    results = retrieve.search("How many leave days?", top_k=2)

    assert embed_calls == [([retrieve.QUERY_PREFIX + "How many leave days?"], False)]
    assert len(fake_conn.calls) == 1
    assert results == [
        {"source": "guide.pdf", "page": 2, "text": "Leave policy text", "similarity": 0.87},
        {"source": "guide.pdf", "page": 5, "text": "Holiday schedule", "similarity": 0.64},
    ]


def test_vector_search_uses_vector_distance_only(monkeypatch):
    fake_conn = DummyConnection([
        ("guide.pdf", 2, "Leave policy text", 0.87),
    ])
    monkeypatch.setattr(retrieve, "embed_texts", lambda texts, show_progress_bar=False: [[0.1, 0.2]])
    monkeypatch.setattr(retrieve, "get_connection", lambda: fake_conn)

    results = retrieve.vector_search("How many leave days?", top_k=1)

    sql, params = fake_conn.calls[0]
    assert "ORDER BY embedding <=>" in sql
    assert "to_tsvector" not in sql
    assert params[0].tolist() == [0.1, 0.2]
    assert results == [
        {"source": "guide.pdf", "page": 2, "text": "Leave policy text", "similarity": 0.87},
    ]
