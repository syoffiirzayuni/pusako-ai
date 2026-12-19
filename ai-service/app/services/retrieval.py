from app.services.embedding import (
    EMBEDDING_MODEL,
    OLLAMA_BASE_URL,
    DEFAULT_TIMEOUT,
    EmbeddingError,
    embed_query,
)
from app.services.vector_store import get_vector_collection


EMBEDDING_DIMENSIONS = 768
DEFAULT_TOP_K = 5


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
    Retrieve the most relevant knowledge chunks for a user query.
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
        retrieved_chunks.append({
            "chunk_id": chunk_id,
            "text": document,
            "metadata": metadata or {},
            "distance": distance,
        })

    return retrieved_chunks
