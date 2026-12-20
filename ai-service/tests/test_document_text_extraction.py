import json

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from app.services.document_text_extraction import (
    DocumentExtractionError,
    UnsupportedFileTypeError,
    extract_document,
    process_reference_directory,
)


def _write_text_pdf(path, page_texts):
    writer = PdfWriter()
    for text in page_texts:
        page = writer.add_blank_page(width=200, height=200)
        if text is None:
            continue
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): font,
            }),
        })
        content = DecodedStreamObject()
        escaped_text = text.encode("cp1252")
        escaped_text = escaped_text.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        content.set_data(b"BT /F1 12 Tf 10 100 Td (" + escaped_text + b") Tj ET")
        page[NameObject("/Contents")] = writer._add_object(content)
    with path.open("wb") as file:
        writer.write(file)


def test_extract_pdf_preserves_text_pages_and_filename(tmp_path):
    pdf_path = tmp_path / "source.pdf"
    _write_text_pdf(pdf_path, ["Text halaman satu", None])

    result = extract_document(pdf_path)

    assert result["source_filename"] == "source.pdf"
    assert result["file_type"] == "pdf"
    assert result["status"] == "success"
    assert result["records"][0] == {
        "source_filename": "source.pdf",
        "file_type": "pdf",
        "page_number": 1,
        "text": "Text halaman satu",
        "status": "success",
    }
    assert result["records"][1]["page_number"] == 2
    assert result["records"][1]["text"] == ""
    assert result["records"][1]["status"] == "empty"


def test_extract_pdf_preserves_curly_quotes_without_mojibake(tmp_path):
    pdf_path = tmp_path / "curly-quotes.pdf"
    source_text = "syara\u2019 \u201cteks\u201d"
    _write_text_pdf(pdf_path, [source_text])

    result = extract_document(pdf_path)
    extracted_text = result["records"][0]["text"]
    mojibake_markers = (
        "\u00e2\u20ac",
        "\u00e2\u20ac\u2122",
        "\u00e2\u20ac\u0153",
        "\u00e2\u20ac\u009d",
        "\ufffd",
    )

    assert extracted_text == source_text
    assert not any(marker in extracted_text for marker in mojibake_markers)


def test_extract_docx_paragraphs_and_table_rows_in_order(tmp_path):
    docx_path = tmp_path / "source.docx"
    document = Document()
    document.add_paragraph("Paragraf pertama")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Kolom A"
    table.cell(0, 1).text = "Kolom B"
    document.add_paragraph("Paragraf terakhir")
    document.save(docx_path)

    result = extract_document(docx_path)

    assert result["source_filename"] == "source.docx"
    assert result["file_type"] == "docx"
    assert result["status"] == "success"
    assert [record["block_type"] for record in result["records"]] == [
        "paragraph",
        "table_row",
        "paragraph",
    ]
    assert result["records"][1]["cells"] == ["Kolom A", "Kolom B"]
    assert result["records"][1]["text"] == "Kolom A\tKolom B"
    assert all(record["source_filename"] == "source.docx" for record in result["records"])


def test_empty_docx_is_marked_empty(tmp_path):
    docx_path = tmp_path / "empty.docx"
    Document().save(docx_path)

    result = extract_document(docx_path)

    assert result["source_filename"] == "empty.docx"
    assert result["file_type"] == "docx"
    assert result["status"] == "empty"
    assert result["records"] == []


def test_unsupported_file_type_has_informative_error(tmp_path):
    source_path = tmp_path / "source.txt"
    source_path.write_text("not supported", encoding="utf-8")

    with pytest.raises(UnsupportedFileTypeError, match="source.txt"):
        extract_document(source_path)


def test_unreadable_file_is_reported_and_other_files_continue(tmp_path):
    reference_dir = tmp_path / "reference"
    processed_dir = tmp_path / "processed"
    reference_dir.mkdir()
    (reference_dir / "broken.pdf").write_text("not a PDF", encoding="utf-8")
    good_document = Document()
    good_document.add_paragraph("Readable document")
    good_document.save(reference_dir / "good.docx")

    results = process_reference_directory(reference_dir, processed_dir)

    assert [result["status"] for result in results] == ["error", "success"]
    assert "Failed to read PDF 'broken.pdf'" in results[0]["error"]
    assert results[1]["source_filename"] == "good.docx"
    error_json = json.loads(
        (processed_dir / "broken.pdf.json").read_text(encoding="utf-8")
    )
    assert error_json["status"] == "error"
    assert (processed_dir / "good.docx.json").is_file()


def test_missing_source_file_has_informative_error(tmp_path):
    with pytest.raises(DocumentExtractionError, match="does not exist"):
        extract_document(tmp_path / "missing.pdf")
