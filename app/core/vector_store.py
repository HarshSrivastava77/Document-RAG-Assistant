"""Qdrant vector database adapter."""

from collections.abc import Sequence
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.config_settings import Settings
from app.schemas import RetrievedChunk, TextChunk
from app.utils.exception_handler import VectorStoreUnavailableError


class VectorStore:
    """Own all Qdrant collection and point operations."""

    def __init__(self, settings: Settings, client: QdrantClient | None = None) -> None:
        """Initialize the Qdrant wrapper.

        Args:
            settings: Application settings.
            client: Optional injected client, including local in-memory clients.
        """
        self._settings = settings
        self._client = client or QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
            timeout=settings.qdrant_timeout_seconds,
        )

    @property
    def collection_name(self) -> str:
        """Return the configured collection name.

        Returns:
            Qdrant collection name.
        """
        return self._settings.qdrant_collection

    def ensure_collection(self) -> None:
        """Create the cosine collection when absent.

        Raises:
            VectorStoreUnavailableError: If Qdrant cannot be reached.
        """
        try:
            if not self._client.collection_exists(self.collection_name):
                self._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=self._settings.vector_size,
                        distance=models.Distance.COSINE,
                    ),
                )
                self._client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="source",
                    field_schema=models.PayloadSchemaType.KEYWORD,
                )
        except Exception as exc:
            raise VectorStoreUnavailableError(
                f"Qdrant collection setup failed: {exc}"
            ) from exc

    def upsert(
        self, chunks: Sequence[TextChunk], vectors: Sequence[Sequence[float]]
    ) -> int:
        """Upsert chunk vectors with stable point IDs.

        Args:
            chunks: Text chunks and metadata.
            vectors: Corresponding embedding vectors.

        Returns:
            Number of points upserted.

        Raises:
            ValueError: If vector and chunk counts differ.
            VectorStoreUnavailableError: If Qdrant fails.
        """
        if len(chunks) != len(vectors):
            raise ValueError("Chunk and vector counts must match")
        if not chunks:
            return 0
        self.ensure_collection()
        points = [
            models.PointStruct(
                id=chunk.point_id,
                vector=list(vector),
                payload={
                    "text": chunk.text,
                    "source": chunk.source,
                    "page": chunk.page,
                    "chunk_index": chunk.chunk_index,
                    "content_hash": chunk.content_hash,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        try:
            self._client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )
        except Exception as exc:
            raise VectorStoreUnavailableError(f"Qdrant upsert failed: {exc}") from exc
        return len(points)

    def search(
        self,
        vector: Sequence[float],
        top_k: int,
        score_threshold: float | None = None,
        source: str | None = None,
    ) -> list[RetrievedChunk]:
        """Run filtered cosine similarity search.

        Args:
            vector: Query vector.
            top_k: Maximum results.
            score_threshold: Optional minimum cosine score.
            source: Optional exact source filename.

        Returns:
            Ranked context chunks.

        Raises:
            VectorStoreUnavailableError: If Qdrant fails.
        """
        self.ensure_collection()
        query_filter = None
        if source:
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="source",
                        match=models.MatchValue(value=source),
                    )
                ]
            )
        try:
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=list(vector),
                query_filter=query_filter,
                limit=top_k,
                score_threshold=score_threshold,
                with_payload=True,
            )
        except Exception as exc:
            raise VectorStoreUnavailableError(f"Qdrant search failed: {exc}") from exc
        results: list[RetrievedChunk] = []
        for point in response.points:
            payload: dict[str, Any] = point.payload or {}
            results.append(
                RetrievedChunk(
                    text=str(payload.get("text", "")),
                    source=str(payload.get("source", "unknown")),
                    page=int(payload.get("page", 1)),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    score=float(point.score),
                )
            )
        return results

    def delete_source(self, source: str, keep_ids: Sequence[str] = ()) -> None:
        """Remove points for a source, except the ones just written.

        Args:
            source: Exact source filename.
            keep_ids: Point IDs of the current version of the source.

        Raises:
            VectorStoreUnavailableError: If Qdrant fails.
        """
        self.ensure_collection()
        selector = models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="source",
                        match=models.MatchValue(value=source),
                    )
                ],
                must_not=(
                    [models.HasIdCondition(has_id=list(keep_ids))] if keep_ids else None
                ),
            )
        )
        try:
            self._client.delete(
                collection_name=self.collection_name,
                points_selector=selector,
                wait=True,
            )
        except Exception as exc:
            raise VectorStoreUnavailableError(
                f"Qdrant source deletion failed: {exc}"
            ) from exc

    def delete_collection(self) -> bool:
        """Delete the configured collection if present.

        Returns:
            Whether a collection was deleted.

        Raises:
            VectorStoreUnavailableError: If Qdrant fails.
        """
        try:
            if not self._client.collection_exists(self.collection_name):
                return False
            return bool(self._client.delete_collection(self.collection_name))
        except Exception as exc:
            raise VectorStoreUnavailableError(
                f"Qdrant collection deletion failed: {exc}"
            ) from exc

    def health(self) -> bool:
        """Check whether Qdrant responds.

        Returns:
            True when the service is reachable.
        """
        try:
            self._client.get_collections()
            return True
        except Exception:
            return False

    def close(self) -> None:
        """Close the underlying Qdrant client."""
        self._client.close()
