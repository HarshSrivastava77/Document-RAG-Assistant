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
async def test_ingest_replaces_source_before_upsert(settings: Settings) -> None:
    """Ingestion removes stale source chunks before stable-ID upsert."""
    pipeline, vector_store, _ = make_pipeline(settings)

    result = await pipeline.ingest([Path("doc.txt")])

    assert result.chunks_upserted == 1
    vector_store.delete_source.assert_called_once_with("doc.txt")
    vector_store.upsert.assert_called_once()


@pytest.mark.asyncio
async def test_query_returns_answer_and_citation(settings: Settings) -> None:
    """Query orchestration maps retrieved chunks into citations."""
    pipeline, _, _ = make_pipeline(settings)

    response = await pipeline.query(QueryRequest(question="What is here?"))

    assert response.answer == "answer"
    assert response.citations[0].filename == "doc.txt"
    assert response.citations[0].score == 0.88
