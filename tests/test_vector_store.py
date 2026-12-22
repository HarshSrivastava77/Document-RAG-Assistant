"""Tests for the Qdrant adapter."""

from unittest.mock import MagicMock

import pytest
from qdrant_client import QdrantClient

from app.config_settings import Settings
from app.core.vector_store import VectorStore
from app.schemas import TextChunk


def test_upsert_search_filter_and_delete(settings: Settings) -> None:
    """Local Qdrant supports idempotent upsert, source filters, and deletion."""
    store = VectorStore(settings, client=QdrantClient(":memory:"))
    chunk = TextChunk(
        point_id="0f3d5b6a-9e18-4dc6-8ad7-087461f5e5a0",
        text="Qdrant stores vectors.",
        source="guide.md",
        page=1,
        chunk_index=0,
        content_hash="digest",
    )
    vector = [1.0] + [0.0] * (settings.vector_size - 1)

    assert store.upsert([chunk], [vector]) == 1
    assert store.upsert([chunk], [vector]) == 1
    results = store.search(vector, top_k=5, source="guide.md")

    assert len(results) == 1
    assert results[0].source == "guide.md"
    store.delete_source("guide.md", keep_ids=[chunk.point_id])
    assert len(store.search(vector, top_k=5)) == 1
    store.delete_source("guide.md")
    assert store.search(vector, top_k=5) == []
    store.close()


def test_api_key_is_sent_to_hosted_qdrant(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hosted clusters such as Qdrant Cloud require an API key."""
    client = MagicMock()
    monkeypatch.setattr("app.core.vector_store.QdrantClient", client)
    settings.qdrant_api_key = "secret"

    VectorStore(settings)

    assert client.call_args.kwargs["api_key"] == "secret"
