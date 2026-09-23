"""Local sentence-transformer embedding adapter."""

import logging
from collections.abc import Sequence

from sentence_transformers import SentenceTransformer

from app.config_settings import Settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generate normalized BGE embeddings locally."""

    def __init__(self, settings: Settings) -> None:
        """Load the configured embedding model from its image cache.

        Args:
            settings: Application settings.
        """
        self._settings = settings
        self._model = SentenceTransformer(
            settings.embedding_model,
            cache_folder=str(settings.embedding_cache_dir),
            device=settings.embedding_device,
            local_files_only=settings.embedding_local_files_only,
        )
        dimension = self._model.get_sentence_embedding_dimension()
        if dimension != settings.vector_size:
            raise ValueError(
                f"Embedding dimension {dimension} does not match VECTOR_SIZE={settings.vector_size}"
            )
        logger.info("embedding_model_loaded", extra={"model": settings.embedding_model})

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed document passages in batches.

        Args:
            texts: Passage text sequence.

        Returns:
            Normalized vectors.
        """
        if not texts:
            return []
        vectors = self._model.encode(
            list(texts),
            batch_size=self._settings.embedding_batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        logger.info("chunks_embedded", extra={"count": len(texts)})
        return vectors.tolist()

    def embed_query(self, query: str) -> list[float]:
        """Embed a retrieval query with the BGE query instruction.

        Args:
            query: User question.

        Returns:
            Normalized query vector.
        """
        text = f"{self._settings.embedding_query_prefix}{query}"
        vector = self._model.encode(
            text, normalize_embeddings=True, show_progress_bar=False
        )
        return vector.tolist()
