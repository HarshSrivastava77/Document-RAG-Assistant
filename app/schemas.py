"""API and internal data models."""

from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field


class LoadedDocument(BaseModel):
    """Text extracted from one logical document page."""

    text: str
    source: str
    page: int
    content_hash: str


class TextChunk(BaseModel):
    """A chunk and its vector-store metadata."""

    point_id: str
    text: str
    source: str
    page: int
    chunk_index: int
    content_hash: str


class RetrievedChunk(BaseModel):
    """A similarity-ranked context chunk."""

    text: str
    source: str
    page: int
    chunk_index: int
    score: float


class Citation(BaseModel):
    """Source attribution returned with an answer."""

    filename: str
    page: int
    score: float


class IngestResponse(BaseModel):
    """Summary of an ingestion operation."""

    files_processed: int
    chunks_upserted: int
    sources: list[str]


class QueryRequest(BaseModel):
    """RAG query options."""

    question: Annotated[str, Field(min_length=1, max_length=10_000)]
    top_k: Annotated[int | None, Field(default=None, ge=1, le=100)]
    score_threshold: Annotated[float | None, Field(default=None, ge=0.0, le=1.0)]
    source: str | None = None
    stream: bool = False


class QueryResponse(BaseModel):
    """Grounded answer and its citations."""

    answer: str
    citations: list[Citation]


class HealthResponse(BaseModel):
    """Service readiness state."""

    status: str
    qdrant: str
    embedding_model: str


class DeleteCollectionResponse(BaseModel):
    """Collection deletion result."""

    deleted: bool
    collection: str


class LLMResult(BaseModel):
    """Generated text and provider usage information."""

    answer: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class FileCandidate(BaseModel):
    """Validated local file queued for ingestion."""

    path: Path
    remove_after_ingest: bool = False


class StreamEvent(BaseModel):
    """Server-sent event payload."""

    event: str
    data: dict[str, Any]
