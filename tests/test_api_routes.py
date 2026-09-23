"""Tests for FastAPI transport behavior."""

from collections.abc import AsyncIterator, Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config_settings import Settings
from app.main import create_app
from app.schemas import Citation, QueryResponse, StreamEvent


@pytest.fixture
def api_client(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, MagicMock]]:
    """Provide an API client backed by an isolated pipeline mock."""
    pipeline = MagicMock()
    pipeline.initialize = AsyncMock()
    pipeline.close = AsyncMock()
    pipeline.qdrant_is_healthy = AsyncMock(return_value=True)
    pipeline.query = AsyncMock(
        return_value=QueryResponse(
            answer="Grounded answer",
            citations=[Citation(filename="guide.pdf", page=2, score=0.91)],
        )
    )
    pipeline.delete_collection = AsyncMock(return_value=True)

    async def stream_query() -> AsyncIterator[StreamEvent]:
        yield StreamEvent(event="token", data={"text": "Grounded "})
        yield StreamEvent(
            event="citations",
            data={"citations": [{"filename": "guide.pdf", "page": 2, "score": 0.91}]},
        )

    pipeline.stream_query.side_effect = lambda _query: stream_query()
    monkeypatch.setattr("app.main.build_pipeline", lambda _settings: pipeline)

    with TestClient(create_app(settings)) as client:
        yield client, pipeline


def test_health_reports_qdrant_readiness(
    api_client: tuple[TestClient, MagicMock],
) -> None:
    """Health returns the model and dependency status."""
    client, pipeline = api_client

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "qdrant": "ok",
        "embedding_model": "BAAI/bge-small-en-v1.5",
    }
    pipeline.qdrant_is_healthy.assert_awaited_once()


def test_frontend_and_static_assets_are_served(
    api_client: tuple[TestClient, MagicMock],
) -> None:
    """The FastAPI root serves the primary browser interface."""
    client, _ = api_client

    page_response = client.get("/")
    css_response = client.get("/static/css/design_tokens.css")

    assert page_response.status_code == 200
    assert "Context desk" in page_response.text
    assert css_response.status_code == 200
    assert "--color-accent" in css_response.text


def test_query_returns_answer_and_citations(
    api_client: tuple[TestClient, MagicMock],
) -> None:
    """Non-streaming queries return the response model as JSON."""
    client, pipeline = api_client

    response = client.post("/query", json={"question": "What changed?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "Grounded answer"
    assert response.json()["citations"][0]["filename"] == "guide.pdf"
    assert pipeline.query.await_args.args[0].question == "What changed?"


def test_streaming_query_uses_sse_frames(
    api_client: tuple[TestClient, MagicMock],
) -> None:
    """Streaming queries serialize pipeline events as SSE."""
    client, _ = api_client

    response = client.post("/query", json={"question": "Stream it", "stream": True})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert 'event: token\ndata: {"text": "Grounded "}' in response.text
    assert "event: citations" in response.text


def test_delete_collection_reports_configured_name(
    api_client: tuple[TestClient, MagicMock],
) -> None:
    """Collection deletion returns the configured collection name."""
    client, pipeline = api_client

    response = client.delete("/collection")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "collection": "test_documents"}
    pipeline.delete_collection.assert_awaited_once()
