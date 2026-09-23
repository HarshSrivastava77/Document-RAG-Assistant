"""Tests for recursive chunking."""

from app.config_settings import Settings
from app.core.text_splitter import TextSplitter
from app.schemas import LoadedDocument


def test_split_is_stable_and_preserves_metadata(settings: Settings) -> None:
    """Repeated splitting yields stable IDs and metadata."""
    document = LoadedDocument(
        text="Paragraph one. " * 100,
        source="notes.md",
        page=3,
        content_hash="abc123",
    )
    splitter = TextSplitter(settings)

    first = splitter.split([document])
    second = splitter.split([document])

    assert len(first) > 1
    assert [chunk.point_id for chunk in first] == [chunk.point_id for chunk in second]
    assert all(chunk.source == "notes.md" and chunk.page == 3 for chunk in first)
    assert [chunk.chunk_index for chunk in first] == list(range(len(first)))
