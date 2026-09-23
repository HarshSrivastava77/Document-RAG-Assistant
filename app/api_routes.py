"""FastAPI transport routes."""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse, StreamingResponse

from app.config_settings import Settings
from app.core.rag_pipeline import RAGPipeline
from app.schemas import (
    DeleteCollectionResponse,
    HealthResponse,
    IngestResponse,
    QueryRequest,
    QueryResponse,
)
from app.utils.exception_handler import RAGError
from app.utils.file_utils import FileIntakeService

router = APIRouter()


def _pipeline(request: Request) -> RAGPipeline:
    """Resolve the application pipeline.

    Args:
        request: Current request.

    Returns:
        Lifespan-managed RAG pipeline.
    """
    return request.app.state.pipeline


def _settings(request: Request) -> Settings:
    """Resolve application settings.

    Args:
        request: Current request.

    Returns:
        Lifespan-managed settings.
    """
    return request.app.state.settings


def _file_intake(request: Request) -> FileIntakeService:
    """Resolve the file intake service.

    Args:
        request: Current request.

    Returns:
        Lifespan-managed intake service.
    """
    return request.app.state.file_intake


async def _sse_events(
    pipeline: RAGPipeline,
    query: QueryRequest,
) -> AsyncIterator[str]:
    """Serialize pipeline events as server-sent events.

    Args:
        pipeline: RAG workflow.
        query: Query request.

    Yields:
        SSE frames.
    """
    try:
        async for event in pipeline.stream_query(query):
            yield f"event: {event.event}\ndata: {json.dumps(event.data)}\n\n"
    except RAGError as exc:
        yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"


@router.post("/ingest", response_model=IngestResponse)
async def ingest_documents(
    request: Request,
    folder_path: Annotated[str | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> IngestResponse:
    """Ingest a server-local folder and/or uploaded documents."""
    paths = await _file_intake(request).prepare(folder_path, files)
    return await _pipeline(request).ingest(paths)


@router.post("/query", response_model=QueryResponse)
async def query_documents(
    request: Request,
    query: QueryRequest,
) -> QueryResponse | StreamingResponse:
    """Answer a question from retrieved context, optionally as SSE."""
    if query.stream:
        settings = _settings(request)
        return StreamingResponse(
            _sse_events(_pipeline(request), query),
            media_type=settings.stream_media_type,
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await _pipeline(request).query(query)


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> Response:
    """Report API and Qdrant readiness."""
    settings = _settings(request)
    healthy = await _pipeline(request).qdrant_is_healthy()
    payload = HealthResponse(
        status="ok" if healthy else "degraded",
        qdrant="ok" if healthy else "unavailable",
        embedding_model=settings.embedding_model,
    )
    return JSONResponse(
        status_code=(
            status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        ),
        content=payload.model_dump(),
    )


@router.delete("/collection", response_model=DeleteCollectionResponse)
async def delete_collection(request: Request) -> DeleteCollectionResponse:
    """Delete the configured Qdrant collection."""
    deleted = await _pipeline(request).delete_collection()
    return DeleteCollectionResponse(
        deleted=deleted,
        collection=_settings(request).qdrant_collection,
    )
