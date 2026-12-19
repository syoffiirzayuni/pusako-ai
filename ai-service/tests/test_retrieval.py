import pytest

from app.services import retrieval


class FakeCollection:
    def __init__(self, count, results=None):
        self.total_count = count
        self.results = results or {}
        self.query_arguments = None

    def count(self):
        return self.total_count

    def query(self, **kwargs):
        self.query_arguments = kwargs
        return self.results


def sample_results():
    return {
        "ids": [["chunk-001", "chunk-002"]],
        "documents": [
            [
                "Mamak memiliki peran dalam kaum.",
                "Sistem kekerabatan Minangkabau bersifat matrilineal.",
            ]
        ],
        "metadatas": [
            [
                {"source": "T1-01.pdf", "page": 2},
                {"source": "T2-01.pdf", "page": 4},
            ]
        ],
        "distances": [[0.15, 0.25]],
    }


def test_retrieve_returns_relevant_chunks(monkeypatch):
    collection = FakeCollection(
        count=2,
        results=sample_results(),
    )

    monkeypatch.setattr(
        retrieval,
        "embed_query",
        lambda *args, **kwargs: ([0.1] * 768, 768),
    )

    results = retrieval.retrieve_relevant_chunks(
        "Apa peran mamak dalam kaum?",
        top_k=5,
        collection=collection,
    )

    assert len(results) == 2
    assert results[0]["chunk_id"] == "chunk-001"
    assert results[0]["text"] == "Mamak memiliki peran dalam kaum."
    assert results[0]["metadata"]["source"] == "T1-01.pdf"
    assert results[0]["distance"] == 0.15


def test_retrieve_limits_results_to_top_k(monkeypatch):
    collection = FakeCollection(
        count=10,
        results=sample_results(),
    )

    monkeypatch.setattr(
        retrieval,
        "embed_query",
        lambda *args, **kwargs: ([0.1] * 768, 768),
    )

    retrieval.retrieve_relevant_chunks(
        "Apa itu pusako tinggi?",
        top_k=3,
        collection=collection,
    )

    assert collection.query_arguments["n_results"] == 3


def test_retrieve_does_not_exceed_collection_count(monkeypatch):
    collection = FakeCollection(
        count=2,
        results=sample_results(),
    )

    monkeypatch.setattr(
        retrieval,
        "embed_query",
        lambda *args, **kwargs: ([0.1] * 768, 768),
    )

    retrieval.retrieve_relevant_chunks(
        "Apa itu pusako?",
        top_k=5,
        collection=collection,
    )

    assert collection.query_arguments["n_results"] == 2


def test_retrieve_returns_empty_for_empty_collection(monkeypatch):
    collection = FakeCollection(count=0)

    def unexpected_embedding(*args, **kwargs):
        pytest.fail("Embedding should not run for an empty collection.")

    monkeypatch.setattr(
        retrieval,
        "embed_query",
        unexpected_embedding,
    )

    results = retrieval.retrieve_relevant_chunks(
        "Apa itu pusako?",
        collection=collection,
    )

    assert results == []


def test_retrieve_rejects_empty_query():
    collection = FakeCollection(count=2)

    with pytest.raises(ValueError, match="Query must not be empty"):
        retrieval.retrieve_relevant_chunks(
            "   ",
            collection=collection,
        )


@pytest.mark.parametrize("top_k", [0, -1, 1.5, True, "5"])
def test_retrieve_rejects_invalid_top_k(top_k):
    collection = FakeCollection(count=2)

    with pytest.raises(ValueError, match="top_k must be a positive integer"):
        retrieval.retrieve_relevant_chunks(
            "Apa itu pusako?",
            top_k=top_k,
            collection=collection,
        )
