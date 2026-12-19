from app.services.embedding import (
    EMBEDDING_MODEL,
    OLLAMA_BASE_URL,
    DEFAULT_TIMEOUT,
    embed_query,
)
from app.services.vector_store import get_vector_collection


EMBEDDING_DIMENSIONS = 768
DEFAULT_TOP_K = 5
MAX_DISTANCE = 0.60



def _get_neighbor_chunks(
    collection,
    retrieved_chunks: list[dict],
) -> list[dict]:
    """
    Add adjacent chunks from the same source,
    including chunks across page boundaries.
    """

    expanded_chunks = []
    seen_ids = set()

    for chunk in retrieved_chunks:
        metadata = chunk.get("metadata") or {}

        source_filename = metadata.get("source_filename")
        source_code = metadata.get("source_code")
        chunk_index = metadata.get("chunk_index")

        # Preserve compatibility with incomplete metadata.
        if (
            not source_filename
            or not isinstance(chunk_index, int)
            or isinstance(chunk_index, bool)
        ):
            if chunk["chunk_id"] not in seen_ids:
                expanded_chunks.append(chunk)
                seen_ids.add(chunk["chunk_id"])
            continue

        source_chunks = collection.get(
            where={"source_filename": source_filename},
            include=["documents", "metadatas"],
        )

        candidates = []

        for neighbor_id, neighbor_text, neighbor_metadata in zip(
            source_chunks["ids"],
            source_chunks["documents"],
            source_chunks["metadatas"],
        ):
            neighbor_metadata = neighbor_metadata or {}

            if neighbor_metadata.get("source_code") != source_code:
                continue

            neighbor_index = neighbor_metadata.get("chunk_index")

            if neighbor_index not in {
                chunk_index - 1,
                chunk_index,
                chunk_index + 1,
            }:
                continue

            candidates.append({
                "chunk_id": neighbor_id,
                "text": neighbor_text,
                "metadata": neighbor_metadata,
                "distance": (
                    chunk["distance"]
                    if neighbor_index == chunk_index
                    else None
                ),
            })

        candidates.sort(
            key=lambda item: item["metadata"]["chunk_index"]
        )

        for candidate in candidates:
            candidate_id = candidate["chunk_id"]

            if candidate_id not in seen_ids:
                expanded_chunks.append(candidate)
                seen_ids.add(candidate_id)

    return expanded_chunks



def retrieve_relevant_chunks(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    *,
    collection=None,
    embedding_model: str = EMBEDDING_MODEL,
    embedding_dimensions: int = EMBEDDING_DIMENSIONS,
    base_url: str = OLLAMA_BASE_URL,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict]:
    """
    Retrieve relevant chunks and their adjacent context.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must not be empty.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    if collection is None:
        collection = get_vector_collection(
            embedding_model=embedding_model,
            embedding_dimensions=embedding_dimensions,
        )

    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_vector, _ = embed_query(
        query,
        model=embedding_model,
        base_url=base_url,
        timeout=timeout,
        expected_dimensions=embedding_dimensions,
    )

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, total_chunks),
        include=["documents", "metadatas", "distances"],
    )

    retrieved_chunks = []

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for chunk_id, document, metadata, distance in zip(
        ids, documents, metadatas, distances
    ):
        if distance > MAX_DISTANCE:
            continue

        retrieved_chunks.append({
            "chunk_id": chunk_id,
            "text": document,
            "metadata": metadata or {},
            "distance": distance,
        })

    return _get_neighbor_chunks(collection, retrieved_chunks)
