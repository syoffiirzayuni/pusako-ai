import json

import pytest

from app.services.vector_store import (
    load_embedding_documents,
    get_vector_collection,
    index_embeddings,
)


def create_embedding_file(folder, filename, chunks, model="embeddinggemma", dimensions=3):
    folder.mkdir(parents=True, exist_ok=True)

    data = {
        "source_filename": filename,
        "source_code": "TEST",
        "file_type": "pdf",
        "embedding_model": model,
        "embedding_dimensions": dimensions,
        "total_chunks": len(chunks),
        "chunks": chunks,
    }

    path = folder / f"{filename}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def sample_chunk(chunk_id="test-001", embedding=None):
    return {
        "chunk_id": chunk_id,
        "source_code": "TEST",
        "source_filename": "test.pdf",
        "file_type": "pdf",
        "chunk_index": 1,
        "page_number": 1,
        "text": "Contoh pengetahuan harto pusako.",
        "embedding": embedding or [0.1, 0.2, 0.3],
    }


def test_load_embedding_documents(tmp_path):
    create_embedding_file(
        tmp_path,
        "test.pdf",
        [sample_chunk()],
    )

    documents, model, dimensions = load_embedding_documents(tmp_path)

    assert len(documents) == 1
    assert model == "embeddinggemma"
    assert dimensions == 3
    assert documents[0]["id"] == "test-001"
    assert documents[0]["text"] == "Contoh pengetahuan harto pusako."


def test_reject_duplicate_chunk_ids(tmp_path):
    create_embedding_file(
        tmp_path,
        "first.pdf",
        [sample_chunk("duplicate-001")],
    )
    create_embedding_file(
        tmp_path,
        "second.pdf",
        [sample_chunk("duplicate-001")],
    )

    with pytest.raises(ValueError, match="Duplicate chunk ID"):
        load_embedding_documents(tmp_path)


def test_reject_wrong_embedding_dimensions(tmp_path):
    create_embedding_file(
        tmp_path,
        "test.pdf",
        [sample_chunk(embedding=[0.1, 0.2])],
    )

    with pytest.raises(ValueError, match="Wrong embedding dimensions"):
        load_embedding_documents(tmp_path)


def test_reject_invalid_embedding_values(tmp_path):
    create_embedding_file(
        tmp_path,
        "test.pdf",
        [sample_chunk(embedding=[0.1, float("nan"), 0.3])],
    )

    with pytest.raises(ValueError, match="Invalid numeric embedding"):
        load_embedding_documents(tmp_path)


def test_reject_empty_text(tmp_path):
    chunk = sample_chunk()
    chunk["text"] = "   "

    create_embedding_file(tmp_path, "test.pdf", [chunk])

    with pytest.raises(ValueError, match="Empty chunk text"):
        load_embedding_documents(tmp_path)


def test_none_metadata_is_omitted(tmp_path):
    chunk = sample_chunk()
    chunk["source_code"] = None

    create_embedding_file(tmp_path, "test.pdf", [chunk])

    documents, _, _ = load_embedding_documents(tmp_path)

    assert "source_code" not in documents[0]["metadata"]
    assert documents[0]["metadata"]["source_filename"] == "test.pdf"




def test_index_embeddings_and_repeat_indexing(tmp_path):
    embeddings_dir = tmp_path / "embeddings"
    database_dir = tmp_path / "chroma_db"

    create_embedding_file(
        embeddings_dir,
        "test.pdf",
        [sample_chunk("test-001"), sample_chunk("test-002")],
    )

    first_result = index_embeddings(
        embeddings_dir=embeddings_dir,
        persist_directory=database_dir,
        allowed_source_codes={"TEST"},
    )

    second_result = index_embeddings(
        embeddings_dir=embeddings_dir,
        persist_directory=database_dir,
        allowed_source_codes={"TEST"},
    )

    assert first_result["indexed_chunks"] == 2
    assert first_result["stored_chunks"] == 2
    assert second_result["indexed_chunks"] == 2
    assert second_result["stored_chunks"] == 2


def test_collection_stores_existing_embeddings(tmp_path):
    collection = get_vector_collection(
        persist_directory=tmp_path / "chroma_db",
        embedding_model="embeddinggemma",
        embedding_dimensions=3,
    )

    collection.upsert(
        ids=["test-001"],
        documents=["Contoh pengetahuan."],
        embeddings=[[0.1, 0.2, 0.3]],
        metadatas=[{"source_filename": "test.pdf"}],
    )

    result = collection.get(
        ids=["test-001"],
        include=["documents", "metadatas", "embeddings"],
    )

    assert collection.count() == 1
    assert result["documents"][0] == "Contoh pengetahuan."
    assert result["metadatas"][0]["source_filename"] == "test.pdf"
    assert len(result["embeddings"][0]) == 3
