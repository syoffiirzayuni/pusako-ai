from __future__ import annotations

import argparse
import json
import logging
import math
import os
from datetime import datetime, timezone
from numbers import Real
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv


load_dotenv()

LOGGER = logging.getLogger(__name__)

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_EMBEDDING_MODEL = "embeddinggemma"
DEFAULT_BATCH_SIZE = 16
DEFAULT_TIMEOUT = 180

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).rstrip("/")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)


class EmbeddingError(RuntimeError):
    """Raised when embedding generation or validation fails."""


def _validate_positive_integer(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise EmbeddingError(f"{name} must be a positive integer.")


def _validate_chunk_document(document: Any) -> tuple[str, str, list[dict[str, Any]]]:
    if not isinstance(document, dict):
        raise EmbeddingError("Each chunk JSON document must contain an object.")

    source_filename = document.get("source_filename")
    if not isinstance(source_filename, str) or not source_filename.strip():
        raise EmbeddingError("Chunk document is missing source_filename.")
    if Path(source_filename).name != source_filename:
        raise EmbeddingError("source_filename must be a file name, not a path.")

    file_type = document.get("file_type")
    if not isinstance(file_type, str) or file_type.lower() not in {"pdf", "docx"}:
        raise EmbeddingError(
            f"{source_filename}: file_type must be 'pdf' or 'docx'."
        )
    file_type = file_type.lower()

    if "source_code" not in document:
        raise EmbeddingError(f"{source_filename}: document is missing source_code.")
    source_code = document["source_code"]
    if source_code is not None and (
        not isinstance(source_code, str) or not source_code.strip()
    ):
        raise EmbeddingError(
            f"{source_filename}: source_code must be a non-empty string or null."
        )

    chunks = document.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        raise EmbeddingError(f"{source_filename}: document has no chunks to embed.")

    seen_ids: set[str] = set()
    for expected_index, chunk in enumerate(chunks, start=1):
        if not isinstance(chunk, dict):
            raise EmbeddingError(f"{source_filename}: every chunk must be an object.")
        for field in ("chunk_id", "source_filename", "file_type", "chunk_index", "text"):
            if field not in chunk:
                raise EmbeddingError(
                    f"{source_filename}: chunk is missing required field '{field}'."
                )
        if not isinstance(chunk["chunk_id"], str) or not chunk["chunk_id"].strip():
            raise EmbeddingError(f"{source_filename}: chunk_id must be non-empty.")
        if chunk["chunk_id"] in seen_ids:
            raise EmbeddingError(
                f"{source_filename}: duplicate chunk_id '{chunk['chunk_id']}'."
            )
        seen_ids.add(chunk["chunk_id"])
        if chunk["source_filename"] != source_filename:
            raise EmbeddingError(
                f"{source_filename}: chunk source_filename does not match document."
            )
        if not isinstance(chunk["file_type"], str) or chunk["file_type"].lower() != file_type:
            raise EmbeddingError(
                f"{source_filename}: chunk file_type does not match document."
            )
        index = chunk["chunk_index"]
        if isinstance(index, bool) or not isinstance(index, int) or index != expected_index:
            raise EmbeddingError(
                f"{source_filename}: chunk_index must be sequential, expected "
                f"{expected_index}."
            )
        if not isinstance(chunk["text"], str) or not chunk["text"].strip():
            raise EmbeddingError(
                f"{source_filename}: chunk '{chunk['chunk_id']}' has empty text."
            )
        if "source_code" not in chunk:
            raise EmbeddingError(
                f"{source_filename}: chunk '{chunk['chunk_id']}' is missing source_code."
            )
        if chunk["source_code"] != source_code:
            raise EmbeddingError(
                f"{source_filename}: chunk source_code does not match document."
            )

        if file_type == "pdf":
            page_number = chunk.get("page_number")
            if (
                isinstance(page_number, bool)
                or not isinstance(page_number, int)
                or page_number < 1
            ):
                raise EmbeddingError(
                    f"{source_filename}: PDF chunk '{chunk['chunk_id']}' "
                    "is missing a valid page_number."
                )
        else:
            if "page_number" in chunk:
                raise EmbeddingError(
                    f"{source_filename}: DOCX chunks must not have page_number."
                )
            block_type = chunk.get("block_type")
            if not isinstance(block_type, str) or not block_type.strip():
                raise EmbeddingError(
                    f"{source_filename}: DOCX chunk '{chunk['chunk_id']}' "
                    "is missing block_type."
                )
            block_index = chunk.get("block_index")
            if block_index is not None and (
                isinstance(block_index, bool)
                or not isinstance(block_index, int)
                or block_index < 1
            ):
                raise EmbeddingError(
                    f"{source_filename}: DOCX block_index must be positive when present."
                )

    return source_filename, file_type, chunks


def _document_input(text: str) -> str:
    return f"title: none | text: {text}"


def _response_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("error"), str):
        return payload["error"]
    return response.text.strip() or response.reason or "No error details returned."


def _validate_vectors(
    payload: Any,
    expected_count: int,
    expected_dimensions: int | None,
) -> tuple[list[list[float]], int]:
    if not isinstance(payload, dict):
        raise EmbeddingError("Ollama returned a non-object JSON response.")
    embeddings = payload.get("embeddings")
    if not isinstance(embeddings, list):
        raise EmbeddingError("Ollama response is missing an embeddings array.")
    if len(embeddings) != expected_count:
        raise EmbeddingError(
            f"Ollama returned {len(embeddings)} vectors for "
            f"{expected_count} input chunks."
        )

    vectors: list[list[float]] = []
    dimensions = expected_dimensions
    for vector_index, vector in enumerate(embeddings, start=1):
        if not isinstance(vector, list) or not vector:
            raise EmbeddingError(
                f"Embedding vector {vector_index} is empty or not an array."
            )
        if dimensions is None:
            dimensions = len(vector)
        if len(vector) != dimensions:
            raise EmbeddingError(
                f"Embedding vector {vector_index} has {len(vector)} dimensions; "
                f"expected {dimensions}."
            )

        numeric_vector: list[float] = []
        for value_index, value in enumerate(vector, start=1):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise EmbeddingError(
                    f"Embedding vector {vector_index}, value {value_index} "
                    "is not a number."
                )
            numeric_value = float(value)
            if not math.isfinite(numeric_value):
                raise EmbeddingError(
                    f"Embedding vector {vector_index}, value {value_index} "
                    "is not finite."
                )
            numeric_vector.append(numeric_value)
        vectors.append(numeric_vector)

    if dimensions is None:
        raise EmbeddingError("Ollama returned no embedding dimensions.")
    return vectors, dimensions


def embed_text_batch(
    texts: list[str],
    *,
    model: str = EMBEDDING_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    timeout: int = DEFAULT_TIMEOUT,
    expected_dimensions: int | None = None,
) -> tuple[list[list[float]], int]:
    if not texts:
        raise EmbeddingError("Cannot request embeddings for an empty batch.")
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise EmbeddingError("Embedding batch contains an empty or invalid text.")
    if not isinstance(model, str) or not model.strip():
        raise EmbeddingError("Embedding model name must not be empty.")
    _validate_positive_integer(timeout, "timeout")

    payload = {
        "model": model,
        "input": [_document_input(text) for text in texts],
        "truncate": False,
    }
    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/embed",
            json=payload,
            timeout=timeout,
        )
    except requests.exceptions.ConnectionError as error:
        raise EmbeddingError(
            f"Cannot connect to Ollama at {base_url}. Ensure Ollama is running."
        ) from error
    except requests.exceptions.Timeout as error:
        raise EmbeddingError(
            f"Timed out while requesting embeddings from {base_url}."
        ) from error
    except requests.exceptions.RequestException as error:
        raise EmbeddingError(f"Ollama embedding request failed: {error}") from error

    if not response.ok:
        detail = _response_detail(response)
        if response.status_code == 404 or (
            "model" in detail.lower() and "not found" in detail.lower()
        ):
            raise EmbeddingError(
                f"Embedding model '{model}' is unavailable in Ollama. "
                f"Pull it with 'ollama pull {model}'. Details: {detail}"
            )
        raise EmbeddingError(
            f"Ollama /api/embed returned HTTP {response.status_code}: {detail}"
        )

    try:
        response_payload = response.json()
    except ValueError as error:
        raise EmbeddingError("Ollama returned invalid JSON for embeddings.") from error

    return _validate_vectors(
        response_payload,
        len(texts),
        expected_dimensions,
    )


def _query_input(text: str) -> str:
    """Format text using EmbeddingGemma retrieval query instruction."""
    return f"task: search result | query: {text.strip()}"


def embed_query(
    query: str,
    *,
    model: str = EMBEDDING_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    timeout: int = DEFAULT_TIMEOUT,
    expected_dimensions: int | None = None,
) -> tuple[list[float], int]:
    """Generate one retrieval query embedding using Ollama."""

    if not isinstance(query, str) or not query.strip():
        raise EmbeddingError("Query must not be empty.")

    if not isinstance(model, str) or not model.strip():
        raise EmbeddingError("Embedding model name must not be empty.")

    _validate_positive_integer(timeout, "timeout")

    if expected_dimensions is not None:
        _validate_positive_integer(expected_dimensions, "expected_dimensions")

    payload = {
        "model": model,
        "input": [_query_input(query)],
        "truncate": False,
    }

    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/embed",
            json=payload,
            timeout=timeout,
        )
    except requests.exceptions.ConnectionError as error:
        raise EmbeddingError(
            f"Cannot connect to Ollama at {base_url}. Ensure Ollama is running."
        ) from error
    except requests.exceptions.Timeout as error:
        raise EmbeddingError(
            f"Timed out while requesting embeddings from {base_url}."
        ) from error
    except requests.exceptions.RequestException as error:
        raise EmbeddingError(
            f"Ollama query embedding request failed: {error}"
        ) from error

    if not response.ok:
        detail = _response_detail(response)

        if response.status_code == 404 or (
            "model" in detail.lower() and "not found" in detail.lower()
        ):
            raise EmbeddingError(
                f"Embedding model '{model}' is unavailable in Ollama. "
                f"Pull it with 'ollama pull {model}'. Details: {detail}"
            )

        raise EmbeddingError(
            f"Ollama /api/embed returned HTTP {response.status_code}: {detail}"
        )

    try:
        response_payload = response.json()
    except ValueError as error:
        raise EmbeddingError(
            "Ollama returned invalid JSON for query embedding."
        ) from error

    vectors, dimensions = _validate_vectors(
        response_payload,
        expected_count=1,
        expected_dimensions=expected_dimensions,
    )

    return vectors[0], dimensions



def embed_document(
    document: dict[str, Any],
    *,
    model: str = EMBEDDING_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    batch_size: int = DEFAULT_BATCH_SIZE,
    timeout: int = DEFAULT_TIMEOUT,
    expected_dimensions: int | None = None,
) -> dict[str, Any]:
    _validate_positive_integer(batch_size, "batch_size")
    source_filename, file_type, chunks = _validate_chunk_document(document)
    if expected_dimensions is not None:
        _validate_positive_integer(expected_dimensions, "expected_dimensions")

    embedded_chunks: list[dict[str, Any]] = []
    dimensions = expected_dimensions
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        texts = [chunk["text"] for chunk in batch]
        vectors, batch_dimensions = embed_text_batch(
            texts,
            model=model,
            base_url=base_url,
            timeout=timeout,
            expected_dimensions=dimensions,
        )
        if dimensions is None:
            dimensions = batch_dimensions
        if len(vectors) != len(batch):
            raise EmbeddingError(
                f"{source_filename}: batch returned an unexpected vector count."
            )
        for chunk, vector in zip(batch, vectors):
            embedded_chunk = dict(chunk)
            embedded_chunk["embedding"] = vector
            embedded_chunks.append(embedded_chunk)

    if len(embedded_chunks) != len(chunks):
        raise EmbeddingError(
            f"{source_filename}: generated {len(embedded_chunks)} embeddings "
            f"for {len(chunks)} chunks."
        )
    if dimensions is None:
        raise EmbeddingError(f"{source_filename}: embedding dimensions are unknown.")

    return {
        "source_filename": source_filename,
        "source_code": document.get("source_code"),
        "file_type": file_type,
        "embedding_model": model,
        "embedding_dimensions": dimensions,
        "batch_size": batch_size,
        "total_chunks": len(embedded_chunks),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "chunks": embedded_chunks,
    }


def process_chunk_directory(
    input_dir: str | Path,
    output_dir: str | Path,
    *,
    model: str = EMBEDDING_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    batch_size: int = DEFAULT_BATCH_SIZE,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict[str, Any]]:
    _validate_positive_integer(batch_size, "batch_size")
    source_directory = Path(input_dir)
    output_directory = Path(output_dir)
    if not source_directory.is_dir():
        raise EmbeddingError(
            f"Chunk input directory '{source_directory}' does not exist "
            "or is not a directory."
        )

    input_files = sorted(
        source_directory.glob("*.json"),
        key=lambda item: item.name.casefold(),
    )
    if not input_files:
        raise EmbeddingError(
            f"No chunk JSON files found in '{source_directory}'."
        )

    output_directory.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    dimensions: int | None = None
    for input_path in input_files:
        try:
            document = json.loads(input_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise EmbeddingError(
                f"Failed to read chunk JSON '{input_path.name}': {error}"
            ) from error

        embedded_document = embed_document(
            document,
            model=model,
            base_url=base_url,
            batch_size=batch_size,
            timeout=timeout,
            expected_dimensions=dimensions,
        )
        if dimensions is None:
            dimensions = embedded_document["embedding_dimensions"]

        output_path = output_directory / f"{embedded_document['source_filename']}.json"
        output_path.write_text(
            json.dumps(embedded_document, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        results.append(embedded_document)
        LOGGER.info(
            "%s: %d embeddings (%d dimensions) -> %s",
            embedded_document["source_filename"],
            embedded_document["total_chunks"],
            embedded_document["embedding_dimensions"],
            output_path,
        )

    return results


def _default_directories() -> tuple[Path, Path]:
    service_dir = Path(__file__).resolve().parents[2]
    knowledge_base_dir = service_dir / "knowledge_base"
    return (
        knowledge_base_dir / "chunks",
        knowledge_base_dir / "embeddings",
    )


def main(argv: list[str] | None = None) -> int:
    default_input_dir, default_output_dir = _default_directories()
    parser = argparse.ArgumentParser(
        description="Generate Ollama embeddings for Knowledge Base chunks."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=default_input_dir,
        help="Directory containing chunk JSON files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output_dir,
        help="Directory where per-source embedding JSON files are written.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Chunks per Ollama request (default: {DEFAULT_BATCH_SIZE}).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds (default: {DEFAULT_TIMEOUT}).",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        process_chunk_directory(
            args.input_dir,
            args.output_dir,
            batch_size=args.batch_size,
            timeout=args.timeout,
        )
    except (EmbeddingError, OSError) as error:
        LOGGER.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
