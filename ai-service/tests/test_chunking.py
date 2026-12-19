import json

import pytest

from app.services.chunking import (
    ChunkingError,
    chunk_document,
    process_extracted_directory,
)


def _write_input(input_dir, filename, document):
    input_dir.mkdir(parents=True, exist_ok=True)
    (input_dir / filename).write_text(
        json.dumps(document, ensure_ascii=False),
        encoding="utf-8",
    )


def test_pdf_chunking_preserves_metadata_page_and_order(tmp_path):
    document = {
        "source_filename": "T1-01_article.pdf",
        "file_type": "pdf",
        "status": "success",
        "records": [
            {"page_number": 1, "text": "Halaman pertama."},
            {"page_number": 2, "text": "Halaman kedua."},
        ],
    }

    result = chunk_document(document)

    assert result["source_code"] == "T1-01"
    assert [chunk["chunk_index"] for chunk in result["chunks"]] == [1, 2]
    assert [chunk["page_number"] for chunk in result["chunks"]] == [1, 2]
    assert [chunk["text"] for chunk in result["chunks"]] == [
        "Halaman pertama.",
        "Halaman kedua.",
    ]
    assert len({chunk["chunk_id"] for chunk in result["chunks"]}) == 2
    required = {
        "chunk_id",
        "source_code",
        "source_filename",
        "file_type",
        "chunk_index",
        "text",
        "page_number",
    }
    assert all(required.issubset(chunk) for chunk in result["chunks"])
    assert all(chunk["file_type"] == "pdf" for chunk in result["chunks"])


def test_long_text_respects_size_overlap_and_preserves_source_text():
    source_text = "abcdefghijklmnopqrstuvwxyz" * 7
    result = chunk_document(
        {
            "source_filename": "T2-01_article.pdf",
            "file_type": "pdf",
            "records": [{"page_number": 4, "text": source_text}],
        },
        chunk_size=40,
        chunk_overlap=10,
    )
    chunks = [chunk["text"] for chunk in result["chunks"]]

    assert len(chunks) > 1
    assert result["chunk_size"] == 40
    assert result["chunk_overlap"] == 10
    assert all(0 < len(chunk) <= 40 for chunk in chunks)
    assert all(chunks[index][-10:] == chunks[index + 1][:10] for index in range(len(chunks) - 1))
    reconstructed = chunks[0] + "".join(chunk[10:] for chunk in chunks[1:])
    assert reconstructed == source_text
    assert all(chunk["page_number"] == 4 for chunk in result["chunks"])


def test_chunking_prefers_sentence_boundaries_when_available():
    document = {
        "source_filename": "T1-02_article.pdf",
        "file_type": "pdf",
        "records": [{
            "page_number": 1,
            "text": "First sentence. Second sentence. Third sentence.",
        }],
    }

    result = chunk_document(document, chunk_size=30, chunk_overlap=5)

    assert result["chunks"][0]["text"].endswith(".")
    assert all(len(chunk["text"]) <= 30 for chunk in result["chunks"])


def test_empty_source_records_do_not_create_empty_chunks():
    result = chunk_document({
        "source_filename": "T3-02_article.pdf",
        "file_type": "pdf",
        "records": [
            {"page_number": 1, "text": ""},
            {"page_number": 2, "text": " \n\t "},
        ],
    })

    assert result["chunks"] == []


def test_docx_preserves_paragraph_and_table_row_locations_without_page_number():
    document = {
        "source_filename": "Ringkasan.docx",
        "file_type": "docx",
        "status": "success",
        "records": [
            {
                "block_type": "paragraph",
                "block_index": 1,
                "text": "Isi paragraf.",
            },
            {
                "block_type": "table_row",
                "block_index": 2,
                "table_number": 1,
                "row_number": 3,
                "text": "Kolom A\tKolom B",
            },
        ],
    }

    result = chunk_document(document)

    assert result["source_code"] is None
    assert [chunk["block_type"] for chunk in result["chunks"]] == [
        "paragraph",
        "table_row",
    ]
    assert [chunk["block_index"] for chunk in result["chunks"]] == [1, 2]
    assert result["chunks"][1]["table_number"] == 1
    assert result["chunks"][1]["row_number"] == 3
    assert all("page_number" not in chunk for chunk in result["chunks"])
    assert all(chunk["source_filename"] == "Ringkasan.docx" for chunk in result["chunks"])


def test_chunks_from_separate_documents_are_written_to_separate_files(tmp_path):
    input_dir = tmp_path / "processed"
    output_dir = tmp_path / "chunks"
    _write_input(input_dir, "T1-01_article.pdf.json", {
        "source_filename": "T1-01_article.pdf",
        "file_type": "pdf",
        "records": [{"page_number": 1, "text": "Dokumen satu."}],
    })
    _write_input(input_dir, "T1-02_article.pdf.json", {
        "source_filename": "T1-02_article.pdf",
        "file_type": "pdf",
        "records": [{"page_number": 1, "text": "Dokumen dua."}],
    })

    results = process_extracted_directory(input_dir, output_dir)

    assert len(results) == 2
    assert sorted(path.name for path in output_dir.glob("*.json")) == [
        "T1-01_article.pdf.json",
        "T1-02_article.pdf.json",
    ]
    assert results[0]["chunks"][0]["text"] == "Dokumen satu."
    assert results[1]["chunks"][0]["text"] == "Dokumen dua."
    assert results[0]["chunks"][0]["source_filename"] != results[1]["chunks"][0]["source_filename"]
    chunk_ids = [
        chunk["chunk_id"]
        for result in results
        for chunk in result["chunks"]
    ]
    assert len(chunk_ids) == len(set(chunk_ids))


@pytest.mark.parametrize(
    ("chunk_size", "chunk_overlap"),
    [(0, 0), (10, 10), (10, -1)],
)
def test_invalid_chunk_configuration_is_rejected(chunk_size, chunk_overlap):
    with pytest.raises(ChunkingError):
        chunk_document(
            {
                "source_filename": "T1-01_article.pdf",
                "file_type": "pdf",
                "records": [],
            },
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )


def test_docx_long_block_is_split_but_keeps_block_metadata():
    text = "Pusako diwariskan melalui kaum. " * 80
    result = chunk_document(
        {
            "source_filename": "notes.docx",
            "file_type": "docx",
            "records": [{
                "block_type": "paragraph",
                "block_index": 7,
                "text": text,
            }],
        },
        chunk_size=100,
        chunk_overlap=20,
    )

    chunks = result["chunks"]
    assert len(chunks) > 1
    assert all(chunk["block_type"] == "paragraph" for chunk in chunks)
    assert all(chunk["block_index"] == 7 for chunk in chunks)
    assert all(len(chunk["text"]) <= 100 for chunk in chunks)
    reconstructed = chunks[0]["text"] + "".join(
        chunk["text"][20:] for chunk in chunks[1:]
    )
    assert reconstructed == text
