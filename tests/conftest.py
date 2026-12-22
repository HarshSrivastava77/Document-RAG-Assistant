"""Shared test fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.config_settings import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[Settings]:
    """Provide isolated application settings.

    Args:
        tmp_path: Pytest temporary directory.

    Yields:
        Test settings.
    """
    yield Settings(
        data_dir=tmp_path,
        upload_dir=tmp_path / "uploads",
        import_dir=tmp_path / "imports",
        embedding_cache_dir=tmp_path / "models",
        qdrant_collection="test_documents",
    )
