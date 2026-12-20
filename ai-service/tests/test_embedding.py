import json
from datetime import datetime

import pytest
import requests

from app.services.embedding import (
    EmbeddingError,
    embed_document,
    embed_query,
    embed_text_batch,
    process_chunk_directory,
)


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self.payload = payload
        self.status_code = status_code
        self.text = text
        self.reason = "test response"
        self.ok = 200 <= status_code < 400

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def _chunk_document(source_filename="T1-01_source.pdf", text_values=None):
    text_values = text_values or ["Chunk satu.", "Chunk dua."]
    file_type = "pdf" if source_filename.endswith(".pdf") else "docx"
    chunks = []
    for index, text in enumerate(text_values, start=1):
        chunk = {
            "chunk_id": f"{source_filename}:{index}",
            "source_code": "T1-01" if source_filename.startswith("T1-01") else None,
            "source_filename": source_filename,
            "file_type": file_type,
            "chunk_index": index,
            "text": text,
        }
        if file_type == "pdf":
            chunk["page_number"] = index
        else:
            chunk["block_type"] = "paragraph"
            chunk["block_index"] = index
        chunks.append(chunk)
    return {
        "source_filename": source_filename,
        "source_code": chunks[0]["source_code"] if chunks else None,
        "file_type": file_type,
        "chunks": chunks,
    }


def _vectors(count, dimensions=3, value=0.25):
    return [[value + index for index in range(dimensions)] for _ in range(count)]


def _mock_success(monkeypatch, dimensions=3):
    calls = []

    def post(url, json, timeout):
        calls.append((url, json, timeout))
        return FakeResponse({"model": "embeddinggemma", "embeddings": _vectors(
            len(json["input"]), dimensions
        )})

    monkeypatch.setattr("app.services.embedding.requests.post", post)
    return calls


def test_reads_chunk_json_batches_requests_and_preserves_metadata(tmp_path, monkeypatch):
    input_dir = tmp_path / "chunks"
    output_dir = tmp_path / "embeddings"
    document = _chunk_document(text_values=["Teks satu.", "Teks dua.", "Teks tiga."])
    input_dir.mkdir()
    (input_dir / "source.json").write_text(
        json.dumps(document, ensure_ascii=False),
        encoding="utf-8",
    )
    calls = _mock_success(monkeypatch, dimensions=4)

    results = process_chunk_directory(
        input_dir,
        output_dir,
        model="embeddinggemma",
        base_url="http://ollama.test/",
        batch_size=2,
    )

    assert len(calls) == 2
    assert all(call[0] == "http://ollama.test/api/embed" for call in calls)
    assert calls[0][1]["model"] == "embeddinggemma"
    assert calls[0][1]["truncate"] is False
    assert calls[0][1]["input"][0] == "title: none | text: Teks satu."
    result = results[0]
    assert result["total_chunks"] == 3
    assert result["embedding_dimensions"] == 4
    assert result["embedding_model"] == "embeddinggemma"
    assert result["batch_size"] == 2
    datetime.fromisoformat(result["created_at"])

    output = json.loads(
        (output_dir / "T1-01_source.pdf.json").read_text(encoding="utf-8")
    )
    for source_chunk, embedded_chunk in zip(document["chunks"], output["chunks"]):
        assert {
            key: embedded_chunk[key]
            for key in source_chunk
        } == source_chunk
        assert len(embedded_chunk["embedding"]) == 4
    assert all(
        isinstance(value, float)
        for chunk in output["chunks"]
        for value in chunk["embedding"]
    )


def test_batch_embedding_checks_vector_count_and_dimensions(monkeypatch):
    def post(url, json, timeout):
        return FakeResponse({"embeddings": _vectors(len(json["input"]), dimensions=2)})

    monkeypatch.setattr("app.services.embedding.requests.post", post)

    vectors, dimensions = embed_text_batch(
        ["one", "two"],
        expected_dimensions=2,
        model="embeddinggemma",
        base_url="http://ollama.test",
    )

    assert len(vectors) == 2
    assert dimensions == 2


def test_dimension_mismatch_between_batches_fails_document_without_output(tmp_path, monkeypatch):
    input_dir = tmp_path / "chunks"
    output_dir = tmp_path / "embeddings"
    input_dir.mkdir()
    document = _chunk_document(text_values=["A", "B", "C"])
    (input_dir / "source.json").write_text(json.dumps(document), encoding="utf-8")
    call_number = 0

    def post(url, json, timeout):
        nonlocal call_number
        call_number += 1
        dimensions = 3 if call_number == 1 else 2
        return FakeResponse({"embeddings": _vectors(len(json["input"]), dimensions)})

    monkeypatch.setattr("app.services.embedding.requests.post", post)

    with pytest.raises(EmbeddingError, match="expected 3"):
        process_chunk_directory(
            input_dir,
            output_dir,
            model="embeddinggemma",
            base_url="http://ollama.test",
            batch_size=2,
        )

    assert not (output_dir / "T1-01_source.pdf.json").exists()


@pytest.mark.parametrize(
    "response_payload",
    [
        {"embeddings": [[0.1], [0.2, 0.3]]},
        {"embeddings": [[0.1], [float("nan")]]},
        {"embeddings": [[0.1], [float("inf")]]},
        {"embeddings": [[0.1], [True]]},
        {"embeddings": [[0.1], ["0.2"]]},
    ],
)
def test_invalid_vectors_are_rejected(monkeypatch, response_payload):
    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        lambda *args, **kwargs: FakeResponse(response_payload),
    )

    with pytest.raises(EmbeddingError):
        embed_text_batch(
            ["first", "second"],
            model="embeddinggemma",
            base_url="http://ollama.test",
        )


def test_wrong_number_of_vectors_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        lambda *args, **kwargs: FakeResponse({"embeddings": [[0.1, 0.2]]}),
    )

    with pytest.raises(EmbeddingError, match="1 vectors for 2"):
        embed_text_batch(
            ["first", "second"],
            model="embeddinggemma",
            base_url="http://ollama.test",
        )


def test_api_failure_and_missing_model_are_reported(monkeypatch):
    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        lambda *args, **kwargs: FakeResponse(
            {"error": "model 'embeddinggemma' not found"},
            status_code=404,
        ),
    )
    with pytest.raises(EmbeddingError, match="ollama pull embeddinggemma"):
        embed_text_batch(
            ["text"],
            model="embeddinggemma",
            base_url="http://ollama.test",
        )

    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        lambda *args, **kwargs: FakeResponse(
            {"error": "server unavailable"},
            status_code=500,
        ),
    )
    with pytest.raises(EmbeddingError, match="HTTP 500"):
        embed_text_batch(
            ["text"],
            model="embeddinggemma",
            base_url="http://ollama.test",
        )


@pytest.mark.parametrize(
    ("exception", "message"),
    [
        (requests.exceptions.ConnectionError("offline"), "Ensure Ollama is running"),
        (requests.exceptions.Timeout("slow"), "Timed out"),
    ],
)
def test_connection_and_timeout_errors_are_explicit(monkeypatch, exception, message):
    def post(*args, **kwargs):
        raise exception

    monkeypatch.setattr("app.services.embedding.requests.post", post)

    with pytest.raises(EmbeddingError, match=message):
        embed_text_batch(
            ["text"],
            model="embeddinggemma",
            base_url="http://ollama.test",
        )


def test_empty_document_and_empty_chunk_are_rejected(monkeypatch):
    with pytest.raises(EmbeddingError, match="no chunks"):
        embed_document({
            "source_filename": "empty.pdf",
            "file_type": "pdf",
            "source_code": None,
            "chunks": [],
        })

    document = _chunk_document(text_values=[""])
    with pytest.raises(EmbeddingError, match="empty text"):
        embed_document(document)

    with pytest.raises(EmbeddingError, match="empty batch"):
        embed_text_batch([], model="embeddinggemma")


def test_documents_are_embedded_separately_and_docx_has_no_page_number(
    tmp_path,
    monkeypatch,
):
    input_dir = tmp_path / "chunks"
    output_dir = tmp_path / "embeddings"
    input_dir.mkdir()
    pdf = _chunk_document("T1-01_article.pdf", ["PDF content."])
    docx = _chunk_document("summary.docx", ["DOCX paragraph."])
    (input_dir / "a.json").write_text(json.dumps(pdf), encoding="utf-8")
    (input_dir / "b.json").write_text(json.dumps(docx), encoding="utf-8")
    calls = _mock_success(monkeypatch, dimensions=3)

    results = process_chunk_directory(
        input_dir,
        output_dir,
        model="embeddinggemma",
        base_url="http://ollama.test",
        batch_size=10,
    )

    assert len(results) == 2
    assert len(calls) == 2
    assert [len(call[1]["input"]) for call in calls] == [1, 1]
    assert "page_number" in results[0]["chunks"][0]
    assert "page_number" not in results[1]["chunks"][0]
    assert results[0]["chunks"][0]["source_filename"] != results[1]["chunks"][0]["source_filename"]
    assert calls[0][1]["input"] == ["title: none | text: PDF content."]
    assert calls[1][1]["input"] == ["title: none | text: DOCX paragraph."]


def test_query_embedding_uses_retrieval_prefix(monkeypatch):
    calls = []

    def post(url, json, timeout):
        calls.append((url, json, timeout))
        return FakeResponse({
            "model": "embeddinggemma",
            "embeddings": [[0.1, 0.2, 0.3]],
        })

    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        post,
    )

    vector, dimensions = embed_query(
        "Apa peran mamak dalam kaum?",
        model="embeddinggemma",
        base_url="http://ollama.test",
        expected_dimensions=3,
    )

    assert len(calls) == 1
    assert calls[0][0] == "http://ollama.test/api/embed"
    assert calls[0][1]["input"] == [
        "task: search result | query: Apa peran mamak dalam kaum?"
    ]
    assert calls[0][1]["truncate"] is False
    assert vector == [0.1, 0.2, 0.3]
    assert dimensions == 3


def test_query_embedding_rejects_empty_query():
    with pytest.raises(EmbeddingError, match="Query must not be empty"):
        embed_query("   ")


def test_query_embedding_rejects_wrong_dimensions(monkeypatch):
    monkeypatch.setattr(
        "app.services.embedding.requests.post",
        lambda *args, **kwargs: FakeResponse({
            "embeddings": [[0.1, 0.2]],
        }),
    )

    with pytest.raises(EmbeddingError, match="expected 3"):
        embed_query(
            "Apa itu pusako tinggi?",
            expected_dimensions=3,
        )

