"""Tests for document loading."""

from pathlib import Path

from app.config_settings import Settings
from app.core.document_loader import DocumentLoader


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
