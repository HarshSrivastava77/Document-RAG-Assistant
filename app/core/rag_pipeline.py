"""Application-level RAG workflow orchestration."""

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

from app.config_settings import Settings
from app.core.document_loader import DocumentLoader
from app.core.embedding_service import EmbeddingService
from app.core.llm_client import GroqLLMClient
from app.core.prompt_builder import PromptBuilder
from app.core.retriever import Retriever
from app.core.text_splitter import TextSplitter
from app.core.vector_store import VectorStore
from app.schemas import (
    Citation,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    RetrievedChunk,
    StreamEvent,
)

logger = logging.getLogger(__name__)


class RAGPipeline:
    """Coordinate ingestion and query services without transport concerns."""

    def __init__(
        self,
        settings: Settings,
        loader: DocumentLoader,
        splitter: TextSplitter,
        embeddings: EmbeddingService,
        vector_store: VectorStore,
        retriever: Retriever,
        prompt_builder: PromptBuilder,
        llm: GroqLLMClient,
    ) -> None:
        """Initialize injected workflow services.

        Args:
            settings: Application settings.
            loader: Document loader.
            splitter: Text splitter.
            embeddings: Embedding service.
            vector_store: Vector database adapter.
            retriever: Retrieval service.
            prompt_builder: Prompt construction service.
            llm: Language model adapter.
        """
        self._settings = settings
        self._loader = loader
        self._splitter = splitter
        self._embeddings = embeddings
        self._vector_store = vector_store
        self._retriever = retriever
        self._prompt_builder = prompt_builder
        self._llm = llm

    async def ingest(self, paths: Sequence[Path]) -> IngestResponse:
        """Load, chunk, embed, and replace files in Qdrant.

        Args:
            paths: Valid document paths.

        Returns:
            Ingestion summary.
        """
        total_chunks = 0
        sources: list[str] = []
        for path in paths:
            documents = await asyncio.to_thread(self._loader.load, path)
            chunks = await asyncio.to_thread(self._splitter.split, documents)
            vectors = await asyncio.to_thread(
                self._embeddings.embed_documents,
                [chunk.text for chunk in chunks],
            )
            source = documents[0].source
            # Write the new version first, so a failure never loses the old one.
            count = await asyncio.to_thread(self._vector_store.upsert, chunks, vectors)
            await asyncio.to_thread(
                self._vector_store.delete_source,
                source,
                [chunk.point_id for chunk in chunks],
            )
            total_chunks += count
            sources.append(source)
            logger.info("file_ingested", extra={"source": source, "chunks": count})
        return IngestResponse(
            files_processed=len(paths),
            chunks_upserted=total_chunks,
            sources=sources,
        )

    async def query(self, request: QueryRequest) -> QueryResponse:
        """Retrieve context and generate a complete answer.

        Args:
            request: Validated query options.

        Returns:
            Answer and citations.
        """
        chunks = await self._retriever.retrieve(
            request.question,
            request.top_k,
            request.score_threshold,
            request.source,
        )
        prompt = self._prompt_builder.build(request.question, chunks)
        result = await self._llm.generate(prompt)
        return QueryResponse(answer=result.answer, citations=self._citations(chunks))

    async def stream_query(self, request: QueryRequest) -> AsyncIterator[StreamEvent]:
        """Retrieve context and stream model tokens and citations.

        Args:
            request: Validated query options.

        Yields:
            Token events followed by a citation event.
        """
        chunks = await self._retriever.retrieve(
            request.question,
            request.top_k,
            request.score_threshold,
            request.source,
        )
        prompt = self._prompt_builder.build(request.question, chunks)
        async for token in self._llm.stream(prompt):
            yield StreamEvent(event="token", data={"token": token})
        yield StreamEvent(
            event="citations",
            data={
                "citations": [
                    citation.model_dump() for citation in self._citations(chunks)
                ]
            },
        )

    async def delete_collection(self) -> bool:
        """Delete all indexed data.

        Returns:
            Whether the collection existed.
        """
        return await asyncio.to_thread(self._vector_store.delete_collection)

    async def initialize(self) -> None:
        """Prepare external storage without preventing degraded API startup."""
        await asyncio.to_thread(self._vector_store.ensure_collection)

    async def qdrant_is_healthy(self) -> bool:
        """Check vector store availability.

        Returns:
            Qdrant health state.
        """
        return await asyncio.to_thread(self._vector_store.health)

    async def close(self) -> None:
        """Release external client resources."""
        await self._llm.close()
        await asyncio.to_thread(self._vector_store.close)

    @staticmethod
    def _citations(chunks: Sequence[RetrievedChunk]) -> list[Citation]:
        """Convert retrieved chunks to source citations.

        Args:
            chunks: Retrieved chunk objects.

        Returns:
            Citation list in retrieval order.
        """
        return [
            Citation(filename=chunk.source, page=chunk.page, score=chunk.score)
            for chunk in chunks
        ]
