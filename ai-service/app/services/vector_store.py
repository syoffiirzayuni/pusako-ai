import json
import math
from pathlib import Path
from typing import Any

import chromadb


BASE_DIR = Path(__file__).resolve().parents[2]
EMBEDDINGS_DIR = BASE_DIR / "knowledge_base" / "embeddings"
CHROMA_DIR = BASE_DIR / "knowledge_base" / "chroma_db"

COLLECTION_NAME = "pusako_knowledge_base"
BATCH_SIZE = 100

ACTIVE_SOURCE_CODES = {
    "T1-01",
    "T1-02",
    "T2-01",
    "T3-02",
    "T4-02",
}


def load_embedding_documents(
    embeddings_dir: Path = EMBEDDINGS_DIR,
    allowed_source_codes: set[str] | None = None,
) -> tuple[list[dict[str, Any]], str, int]:
    """Load and validate embedding JSON files."""

    documents = []
    expected_model = None
    expected_dimensions = None
    seen_ids = set()

    files = sorted(embeddings_dir.glob("*.json"))

    if not files:
        raise ValueError(f"No embedding JSON files found in {embeddings_dir}")

    for file_path in files:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        model = data.get("embedding_model")
        dimensions = data.get("embedding_dimensions")
        chunks = data.get("chunks")

        if (
            not model
            or not isinstance(dimensions, int)
            or isinstance(dimensions, bool)
            or dimensions <= 0
        ):
            raise ValueError(
                f"Invalid embedding configuration: {file_path.name}"
            )

        if not isinstance(chunks, list):
            raise ValueError(f"Invalid chunks field: {file_path.name}")

        if expected_model is None:
            expected_model = model
            expected_dimensions = dimensions
        elif model != expected_model or dimensions != expected_dimensions:
            raise ValueError(
                f"Inconsistent embedding configuration in {file_path.name}"
            )

        for chunk in chunks:
            if (
                allowed_source_codes is not None
                and chunk.get("source_code") not in allowed_source_codes
            ):
                continue

            chunk_id = chunk.get("chunk_id")
            text = chunk.get("text")
            embedding = chunk.get("embedding")

            if not isinstance(chunk_id, str) or not chunk_id.strip():
                raise ValueError(
                    f"Invalid chunk ID in {file_path.name}"
                )

            if chunk_id in seen_ids:
                raise ValueError(f"Duplicate chunk ID: {chunk_id}")

            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"Empty chunk text: {chunk_id}")

            if not isinstance(embedding, list):
                raise ValueError(f"Invalid embedding: {chunk_id}")

            if len(embedding) != dimensions:
                raise ValueError(
                    f"Wrong embedding dimensions: {chunk_id}"
                )

            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                for value in embedding
            ):
                raise ValueError(
                    f"Invalid numeric embedding: {chunk_id}"
                )

            metadata = {}

            metadata_fields = [
                "source_code",
                "source_filename",
                "file_type",
                "chunk_index",
                "page_number",
                "block_type",
                "block_index",
                "table_number",
                "row_number",
            ]

            for field in metadata_fields:
                value = chunk.get(field)

                if value is not None:
                    metadata[field] = value

            documents.append({
                "id": chunk_id,
                "text": text,
                "embedding": embedding,
                "metadata": metadata,
            })

            seen_ids.add(chunk_id)

    return documents, expected_model, expected_dimensions


def get_vector_collection(
    persist_directory: Path = CHROMA_DIR,
    embedding_model: str = "embeddinggemma",
    embedding_dimensions: int = 768,
):
    """Create or retrieve the persistent ChromaDB collection."""

    client = chromadb.PersistentClient(path=str(persist_directory))

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "embedding_model": embedding_model,
            "embedding_dimensions": embedding_dimensions,
        },
    )

    existing_metadata = collection.metadata or {}

    if (
        existing_metadata.get("embedding_model") != embedding_model
        or existing_metadata.get("embedding_dimensions")
        != embedding_dimensions
    ):
        raise ValueError(
            "Collection embedding configuration does not match input data."
        )

    return collection


def index_embeddings(
    embeddings_dir: Path = EMBEDDINGS_DIR,
    persist_directory: Path = CHROMA_DIR,
    allowed_source_codes: set[str] | None = None,
) -> dict[str, Any]:
    """Index active knowledge base embeddings into ChromaDB."""

    if allowed_source_codes is None:
        allowed_source_codes = ACTIVE_SOURCE_CODES

    documents, model, dimensions = load_embedding_documents(
        embeddings_dir,
        allowed_source_codes=allowed_source_codes,
    )

    collection = get_vector_collection(
        persist_directory=persist_directory,
        embedding_model=model,
        embedding_dimensions=dimensions,
    )

    # Remove old entries from sources that are no longer allowed.
    existing = collection.get(include=["metadatas"])

    stale_ids = [
        chunk_id
        for chunk_id, metadata in zip(
            existing["ids"],
            existing["metadatas"],
        )
        if (metadata or {}).get("source_code") not in allowed_source_codes
    ]

    if stale_ids:
        collection.delete(ids=stale_ids)

    # Insert or update active embeddings in batches.
    for start in range(0, len(documents), BATCH_SIZE):
        batch = documents[start:start + BATCH_SIZE]

        collection.upsert(
            ids=[item["id"] for item in batch],
            documents=[item["text"] for item in batch],
            embeddings=[item["embedding"] for item in batch],
            metadatas=[item["metadata"] for item in batch],
        )

    return {
        "collection_name": COLLECTION_NAME,
        "embedding_model": model,
        "embedding_dimensions": dimensions,
        "indexed_chunks": len(documents),
        "stored_chunks": collection.count(),
        "removed_stale_chunks": len(stale_ids),
    }


if __name__ == "__main__":
    result = index_embeddings()

    print("\n=== VECTOR DATABASE INDEXING ===")

    for key, value in result.items():
        print(f"{key}: {value}")
