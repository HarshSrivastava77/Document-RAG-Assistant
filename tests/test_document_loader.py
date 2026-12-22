"""Tests for document loading."""

from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from app.config_settings import Settings
from app.core.document_loader import DocumentLoader
from app.utils.exception_handler import InvalidDocumentError


def test_load_text_preserves_filename_and_page(
    tmp_path: Path, settings: Settings
) -> None:
    """TXT files become one page with source metadata."""
    path = tmp_path / "guide.txt"
    path.write_text("Useful reference text.", encoding="utf-8")

    pages = DocumentLoader(settings).load(path)

    assert len(pages) == 1
    assert pages[0].source == "guide.txt"
    assert pages[0].page == 1
    assert pages[0].text == "Useful reference text."


@pytest.mark.parametrize("filename", ["broken.pdf", "broken.docx"])
def test_corrupt_files_are_reported_as_invalid(
    tmp_path: Path, settings: Settings, filename: str
) -> None:
    """Damaged files give a clear error instead of a server error."""
    path = tmp_path / filename
    path.write_bytes(b"this is not a real document")

    with pytest.raises(InvalidDocumentError, match="Could not read"):
        DocumentLoader(settings).load(path)


def test_password_protected_pdf_is_reported_as_invalid(
    tmp_path: Path, settings: Settings
) -> None:
    """Encrypted PDFs cannot be read without their password."""
    path = tmp_path / "locked.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("password", algorithm="RC4-128")
    writer.write(path)

    with pytest.raises(InvalidDocumentError, match="Could not read"):
        DocumentLoader(settings).load(path)


def test_docx_tables_are_extracted_in_order(tmp_path: Path, settings: Settings) -> None:
    """Table content is searchable, not only paragraphs."""
    path = tmp_path / "resume.docx"
    document = Document()
    document.add_paragraph("Skills")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "FastAPI"
    document.add_paragraph("Projects")
    document.save(str(path))

    pages = DocumentLoader(settings).load(path)

    assert pages[0].text == "Skills\nPython | FastAPI\nProjects"
