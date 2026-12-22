"""Tests for pipeline orchestration."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.config_settings import Settings
from app.core.prompt_builder import PromptBuilder
from app.core.rag_pipeline import RAGPipeline
from app.schemas import (
    LLMResult,
    LoadedDocument,
    QueryRequest,
    RetrievedChunk,
    TextChunk,
)
from app.utils.exception_handler import VectorStoreUnavailableError


def make_pipeline(settings: Settings) -> tuple[RAGPipeline, MagicMock, MagicMock]:
    """Build a pipeline with mocked external adapters.

    Args:
        settings: Test settings.

    Returns:
        Pipeline, vector store mock, and LLM mock.
    """
    loader = MagicMock()
    loader.load.return_value = [
        LoadedDocument(text="body", source="doc.txt", page=1, content_hash="hash")
    ]
    splitter = MagicMock()
    splitter.split.return_value = [
        TextChunk(
            point_id="5a7c410d-9ca8-4f78-af36-8299af86799a",
            text="body",
            source="doc.txt",
            page=1,
            chunk_index=0,
            content_hash="hash",
        )
    ]
    embeddings = MagicMock()
    embeddings.embed_documents.return_value = [[0.0] * settings.vector_size]
    vector_store = MagicMock()
    vector_store.upsert.return_value = 1
    retriever = MagicMock()
    retriever.retrieve = AsyncMock(
        return_value=[
            RetrievedChunk(
                text="body", source="doc.txt", page=1, chunk_index=0, score=0.88
            )
        ]
    )
    llm = MagicMock()
    llm.generate = AsyncMock(return_value=LLMResult(answer="answer"))
    llm.close = AsyncMock()
    return (
        RAGPipeline(
            settings,
            loader,
            splitter,
            embeddings,
            vector_store,
            retriever,
            PromptBuilder(),
            llm,
        ),
        vector_store,
        llm,
    )


@pytest.mark.asyncio
async def test_ingest_removes_stale_chunks_after_upsert(settings: Settings) -> None:
    """The old version is only removed once the new one is stored."""
    pipeline, vector_store, _ = make_pipeline(settings)

    result = await pipeline.ingest([Path("doc.txt")])

    assert result.chunks_upserted == 1
    assert [call[0] for call in vector_store.method_calls] == [
        "upsert",
        "delete_source",
    ]
    vector_store.delete_source.assert_called_once_with(
        "doc.txt", ["5a7c410d-9ca8-4f78-af36-8299af86799a"]
    )


@pytest.mark.asyncio
async def test_failed_upsert_keeps_the_previous_version(settings: Settings) -> None:
    """A storage failure must not delete the already indexed chunks."""
    pipeline, vector_store, _ = make_pipeline(settings)
    vector_store.upsert.side_effect = VectorStoreUnavailableError("down")

    with pytest.raises(VectorStoreUnavailableError):
        await pipeline.ingest([Path("doc.txt")])

    vector_store.delete_source.assert_not_called()


@pytest.mark.asyncio
async def test_query_returns_answer_and_citation(settings: Settings) -> None:
    """Query orchestration maps retrieved chunks into citations."""
    pipeline, _, _ = make_pipeline(settings)

    response = await pipeline.query(QueryRequest(question="What is here?"))

    assert response.answer == "answer"
    assert response.citations[0].filename == "doc.txt"
    assert response.citations[0].score == 0.88
