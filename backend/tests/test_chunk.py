import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chunk import chunk_pages


def test_chunk_pages_basic_and_overlap():
    words = [f"w{i}" for i in range(10)]
    pages = [{"source": "doc.pdf", "page": 3, "text": " ".join(words)}]

    chunks = chunk_pages(pages, chunk_size=6, overlap=2)

    assert len(chunks) == 2
    assert chunks[0] == {
        "source": "doc.pdf",
        "page": 3,
        "text": "w0 w1 w2 w3 w4 w5",
    }
    assert chunks[1] == {
        "source": "doc.pdf",
        "page": 3,
        "text": "w4 w5 w6 w7 w8 w9",
    }


def test_chunk_pages_empty_list():
    assert chunk_pages([]) == []


def test_chunk_pages_invalid_args():
    pages = [{"source": "doc.pdf", "page": 1, "text": "hello world"}]
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=5, overlap=5)
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=5, overlap=-1)
