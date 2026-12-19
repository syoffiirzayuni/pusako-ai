from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150

_SOURCE_CODE_PATTERN = re.compile(r"^(T\d+-\d+)(?:_|$)", re.IGNORECASE)
_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
_SENTENCE_BREAK = re.compile(r"[.!?](?=\s|$)")
_WHITESPACE_BREAK = re.compile(r"\s+")


class ChunkingError(ValueError):
    """Raised when extracted document data cannot be chunked safely."""


def _validate_chunk_options(chunk_size: int, chunk_overlap: int) -> None:
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1:
        raise ChunkingError("chunk_size must be a positive integer.")
    if (
        isinstance(chunk_overlap, bool)
        or not isinstance(chunk_overlap, int)
        or chunk_overlap < 0
        or chunk_overlap >= chunk_size
    ):
        raise ChunkingError("chunk_overlap must be an integer from 0 to chunk_size - 1.")


def _find_chunk_end(
    text: str,
    start: int,
    limit: int,
    chunk_overlap: int,
) -> int:
    available = limit - start
    minimum_end = start + max(chunk_overlap + 1, (available + 1) // 2)

    for boundary_pattern in (_PARAGRAPH_BREAK, _SENTENCE_BREAK, _WHITESPACE_BREAK):
        boundaries = [
            match.end()
            for match in boundary_pattern.finditer(text, start, limit)
            if match.end() >= minimum_end
        ]
        if boundaries:
            return boundaries[-1]
    return limit


def split_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    _validate_chunk_options(chunk_size, chunk_overlap)
    if not isinstance(text, str):
        raise ChunkingError("Source record text must be a string.")
    if not text.strip():
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        limit = min(start + chunk_size, len(text))
        end = (
            limit
            if limit == len(text)
            else _find_chunk_end(text, start, limit, chunk_overlap)
        )
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk)
        if end == len(text):
            break

        next_start = end - chunk_overlap
        if next_start <= start:
            raise ChunkingError("Chunking failed to advance through source text.")
        start = next_start

    return chunks


def _source_code(document: dict[str, Any], source_filename: str) -> str | None:
    source_code = document.get("source_code")
    if source_code is not None:
        if not isinstance(source_code, str) or not source_code.strip():
            raise ChunkingError("source_code must be a non-empty string or null.")
        return source_code.strip().upper()

    match = _SOURCE_CODE_PATTERN.match(source_filename)
    return match.group(1).upper() if match else None


def _validate_document(document: Any) -> tuple[str, str, list[dict[str, Any]]]:
    if not isinstance(document, dict):
        raise ChunkingError("Each extracted JSON document must contain an object.")

    source_filename = document.get("source_filename")
    if not isinstance(source_filename, str) or not source_filename.strip():
        raise ChunkingError("Extracted document is missing source_filename.")
    if Path(source_filename).name != source_filename:
        raise ChunkingError("source_filename must be a file name, not a path.")

    raw_file_type = document.get("file_type")
    if not isinstance(raw_file_type, str):
        raise ChunkingError(f"{source_filename}: file_type must be a string.")
    file_type = raw_file_type.lower()
    if file_type not in {"pdf", "docx"}:
        raise ChunkingError(
            f"{source_filename}: unsupported file_type '{raw_file_type}'."
        )

    records = document.get("records")
    if not isinstance(records, list):
        raise ChunkingError(f"{source_filename}: records must be a list.")
    if any(not isinstance(record, dict) for record in records):
        raise ChunkingError(f"{source_filename}: every record must be an object.")

    return source_filename, file_type, records


def chunk_document(
    document: dict[str, Any],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> dict[str, Any]:
    _validate_chunk_options(chunk_size, chunk_overlap)
    source_filename, file_type, records = _validate_document(document)
    source_code = _source_code(document, source_filename)

    chunks: list[dict[str, Any]] = []
    for record in records:
        text = record.get("text")
        if not isinstance(text, str):
            raise ChunkingError(
                f"{source_filename}: each source record must have string text."
            )
        if not text.strip():
            continue

        location: dict[str, Any]
        if file_type == "pdf":
            page_number = record.get("page_number")
            if (
                isinstance(page_number, bool)
                or not isinstance(page_number, int)
                or page_number < 1
            ):
                raise ChunkingError(
                    f"{source_filename}: PDF record is missing a valid page_number."
                )
            location = {"page_number": page_number}
        else:
            block_type = record.get("block_type")
            block_index = record.get("block_index")
            if not isinstance(block_type, str) or not block_type.strip():
                raise ChunkingError(
                    f"{source_filename}: DOCX record is missing block_type."
                )
            if (
                isinstance(block_index, bool)
                or not isinstance(block_index, int)
                or block_index < 1
            ):
                raise ChunkingError(
                    f"{source_filename}: DOCX record is missing a valid block_index."
                )
            location = {
                "block_type": block_type,
                "block_index": block_index,
            }
            for key in ("table_number", "row_number"):
                if key in record:
                    location[key] = record[key]

        for text_part in split_text(text, chunk_size, chunk_overlap):
            chunk_index = len(chunks) + 1
            chunk: dict[str, Any] = {
                "chunk_id": (
                    f"{source_code or 'uncoded'}:"
                    f"{source_filename}:{chunk_index:05d}"
                ),
                "source_code": source_code,
                "source_filename": source_filename,
                "file_type": file_type,
                "chunk_index": chunk_index,
                "text": text_part,
                **location,
            }
            chunks.append(chunk)

    return {
        "source_filename": source_filename,
        "source_code": source_code,
        "file_type": file_type,
        "source_status": document.get("status"),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "chunks": chunks,
    }


def process_extracted_directory(
    input_dir: str | Path,
    output_dir: str | Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    _validate_chunk_options(chunk_size, chunk_overlap)
    source_directory = Path(input_dir)
    output_directory = Path(output_dir)
    if not source_directory.is_dir():
        raise ChunkingError(
            f"Processed input directory '{source_directory}' does not exist "
            "or is not a directory."
        )

    output_directory.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    for input_path in sorted(
        source_directory.glob("*.json"),
        key=lambda item: item.name.casefold(),
    ):
        try:
            document = json.loads(input_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ChunkingError(
                f"Failed to read extracted JSON '{input_path.name}': {error}"
            ) from error

        chunked_document = chunk_document(document, chunk_size, chunk_overlap)
        output_path = output_directory / f"{chunked_document['source_filename']}.json"
        output_path.write_text(
            json.dumps(chunked_document, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        results.append(chunked_document)
        LOGGER.info(
            "%s: %d chunks -> %s",
            chunked_document["source_filename"],
            len(chunked_document["chunks"]),
            output_path,
        )

    return results


def _default_directories() -> tuple[Path, Path]:
    service_dir = Path(__file__).resolve().parents[2]
    knowledge_base_dir = service_dir / "knowledge_base"
    return (
        knowledge_base_dir / "processed",
        knowledge_base_dir / "chunks",
    )


def main(argv: list[str] | None = None) -> int:
    default_input_dir, default_output_dir = _default_directories()
    parser = argparse.ArgumentParser(
        description="Chunk extracted PDF and DOCX text into per-source JSON files."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=default_input_dir,
        help="Directory containing Text Extraction JSON files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output_dir,
        help="Directory where per-source chunk JSON files are written.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help="Maximum characters per chunk (default: 1000).",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=DEFAULT_CHUNK_OVERLAP,
        help="Characters shared between chunks (default: 150).",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        process_extracted_directory(
            args.input_dir,
            args.output_dir,
            args.chunk_size,
            args.chunk_overlap,
        )
    except (ChunkingError, OSError) as error:
        LOGGER.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
