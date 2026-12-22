"""Tests for HTTP ingestion inputs."""

import asyncio

import pytest

from app.config_settings import Settings
from app.utils.exception_handler import InvalidDocumentError
from app.utils.file_utils import FileIntakeService


def test_folder_ingestion_reads_the_import_directory(settings: Settings) -> None:
    """Folders inside the import directory are accepted."""
    settings.import_dir.mkdir()
    document = settings.import_dir / "guide.md"
    document.write_text("Hello", encoding="utf-8")

    paths = asyncio.run(
        FileIntakeService(settings).prepare(str(settings.import_dir), None)
    )

    assert paths == [document]


def test_folder_ingestion_rejects_other_directories(settings: Settings) -> None:
    """API callers cannot index arbitrary folders on the server."""
    settings.import_dir.mkdir()
    (settings.data_dir / "private.txt").write_text("secret", encoding="utf-8")

    for folder in (settings.data_dir, settings.import_dir / ".."):
        with pytest.raises(InvalidDocumentError, match="must be inside"):
            asyncio.run(FileIntakeService(settings).prepare(str(folder), None))
