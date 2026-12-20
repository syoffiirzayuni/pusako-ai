from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Iterator

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


LOGGER = logging.getLogger(__name__)


class DocumentExtractionError(RuntimeError):
    """Raised when a supported document cannot be read."""


class UnsupportedFileTypeError(DocumentExtractionError):
    """Raised when a file is not a PDF or DOCX."""


def _file_type(path: Path) -> str:
    extension = path.suffix.lower()
    if extension == ".pdf":
        return "pdf"
    if extension == ".docx":
        return "docx"
    supported = ".pdf and .docx"
    actual = extension or "(no extension)"
    raise UnsupportedFileTypeError(
        f"Unsupported file type '{actual}' for '{path.name}'. "
        f"Supported file types are {supported}."
    )


def _result_status(records: list[dict[str, Any]]) -> str:
    if any(record.get("status") == "error" for record in records):
        return "partial_error"
    if not records or all(record.get("status") == "empty" for record in records):
        return "empty"
    return "success"


def _extract_pdf(path: Path) -> dict[str, Any]:
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise DocumentExtractionError(
                f"PDF '{path.name}' is encrypted and no password was provided."
            )

        records: list[dict[str, Any]] = []
        for page_number, page in enumerate(reader.pages, start=1):
            record: dict[str, Any] = {
                "source_filename": path.name,
                "file_type": "pdf",
                "page_number": page_number,
                "text": "",
                "status": "success",
            }
            try:
                text = page.extract_text() or ""
                record["text"] = text
                if not text.strip():
                    record["status"] = "empty"
                    record["message"] = "Page contains no extractable text."
            except Exception as error:
                record["status"] = "error"
                record["error"] = (
                    f"Failed to extract page {page_number}: "
                    f"{type(error).__name__}: {error}"
                )
                LOGGER.error("%s: %s", path.name, record["error"])
            records.append(record)

        return {
            "source_filename": path.name,
            "file_type": "pdf",
            "status": _result_status(records),
            "records": records,
        }
    except DocumentExtractionError:
        raise
    except Exception as error:
        raise DocumentExtractionError(
            f"Failed to read PDF '{path.name}': "
            f"{type(error).__name__}: {error}"
        ) from error


def _iter_docx_blocks(document: Any) -> Iterator[tuple[str, Any]]:
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield "paragraph", Paragraph(child, document)
        elif child.tag == qn("w:tbl"):
            yield "table", Table(child, document)


def _extract_docx(path: Path) -> dict[str, Any]:
    try:
        document = Document(str(path))
        records: list[dict[str, Any]] = []
        table_number = 0

        for block_type, block in _iter_docx_blocks(document):
            if block_type == "paragraph":
                text = block.text
                if text.strip():
                    records.append({
                        "source_filename": path.name,
                        "file_type": "docx",
                        "block_type": "paragraph",
                        "block_index": len(records) + 1,
                        "text": text,
                    })
                continue

            table_number += 1
            for row_number, row in enumerate(block.rows, start=1):
                cells = [cell.text for cell in row.cells]
                text = "\t".join(cells)
                if text.strip():
                    records.append({
                        "source_filename": path.name,
                        "file_type": "docx",
                        "block_type": "table_row",
                        "block_index": len(records) + 1,
                        "table_number": table_number,
                        "row_number": row_number,
                        "cells": cells,
                        "text": text,
                    })

        return {
            "source_filename": path.name,
            "file_type": "docx",
            "status": "success" if records else "empty",
            "records": records,
        }
    except Exception as error:
        raise DocumentExtractionError(
            f"Failed to read DOCX '{path.name}': "
            f"{type(error).__name__}: {error}"
        ) from error


def extract_document(source_path: str | Path) -> dict[str, Any]:
    path = Path(source_path)
    file_type = _file_type(path)
    if not path.is_file():
        raise DocumentExtractionError(
            f"Source file '{path}' does not exist or is not a file."
        )

    if file_type == "pdf":
        return _extract_pdf(path)
    return _extract_docx(path)


def _error_result(path: Path, error: DocumentExtractionError) -> dict[str, Any]:
    extension = path.suffix.lower().lstrip(".")
    return {
        "source_filename": path.name,
        "file_type": extension or "unknown",
        "status": "error",
        "records": [],
        "error": str(error),
    }


def process_reference_directory(
    reference_dir: str | Path,
    processed_dir: str | Path,
) -> list[dict[str, Any]]:
    source_directory = Path(reference_dir)
    output_directory = Path(processed_dir)
    if not source_directory.is_dir():
        raise DocumentExtractionError(
            f"Reference directory '{source_directory}' does not exist "
            "or is not a directory."
        )

    output_directory.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    for source_path in sorted(source_directory.iterdir(), key=lambda item: item.name.casefold()):
        if not source_path.is_file():
            continue
        try:
            result = extract_document(source_path)
        except DocumentExtractionError as error:
            result = _error_result(source_path, error)
            LOGGER.error("%s", error)

        output_path = output_directory / f"{source_path.name}.json"
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        results.append(result)
    return results


def _default_directories() -> tuple[Path, Path]:
    service_dir = Path(__file__).resolve().parents[2]
    knowledge_base_dir = service_dir / "knowledge_base"
    return (
        knowledge_base_dir / "reference",
        knowledge_base_dir / "processed",
    )


def main(argv: list[str] | None = None) -> int:
    default_reference_dir, default_processed_dir = _default_directories()
    parser = argparse.ArgumentParser(
        description="Extract local PDF and DOCX reference files to JSON."
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        default=default_reference_dir,
        help="Directory containing source PDF and DOCX files.",
    )
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=default_processed_dir,
        help="Directory where per-source JSON files are written.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        results = process_reference_directory(
            args.reference_dir,
            args.processed_dir,
        )
    except DocumentExtractionError as error:
        LOGGER.error("%s", error)
        return 1

    for result in results:
        output_name = f"{result['source_filename']}.json"
        LOGGER.info(
            "%s: %s -> %s",
            result["source_filename"],
            result["status"],
            args.processed_dir / output_name,
        )
    return 1 if any(result["status"] in {"error", "partial_error"} for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
