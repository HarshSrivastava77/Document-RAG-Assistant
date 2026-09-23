"""Similarity retrieval service."""

import asyncio
import logging
from time import perf_counter

from app.config_settings import Settings
from app.core.embedding_service import EmbeddingService
from app.core.vector_store import VectorStore
from app.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


class Retriever:
    """Embed queries and retrieve ranked context."""

    def __init__(
        self,
        settings: Settings,
        embeddings: EmbeddingService,
        vector_store: VectorStore,
    ) -> None:
        """Initialize retrieval dependencies.

        Args:
            settings: Application settings.
            embeddings: Query embedding service.
            vector_store: Qdrant adapter.
        """
        self._settings = settings
        self._embeddings = embeddings
        self._vector_store = vector_store

    async def retrieve(
        self,
        question: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
        source: str | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve context for a question.

        Args:
            question: User question.
            top_k: Optional result limit override.
            score_threshold: Optional minimum score override.
            source: Optional source filename filter.

        Returns:
            Ranked chunks.
        """
        started = perf_counter()
        vector = await asyncio.to_thread(self._embeddings.embed_query, question)
        threshold = (
            score_threshold
            if score_threshold is not None
            else self._settings.retrieval_score_threshold
        )
        results = await asyncio.to_thread(
            self._vector_store.search,
            vector,
            top_k or self._settings.retrieval_top_k,
            threshold,
            source,
        )
        logger.info(
            "retrieval_completed",
            extra={
                "result_count": len(results),
                "latency_ms": round((perf_counter() - started) * 1000, 2),
                "source_filter": source,
            },
        )
        return results
