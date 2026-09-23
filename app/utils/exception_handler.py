"""Application exceptions and FastAPI handlers."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class RAGError(Exception):
    """Base application error."""


class InvalidDocumentError(RAGError):
    """Raised for unsupported or unreadable documents."""


class VectorStoreUnavailableError(RAGError):
    """Raised when Qdrant cannot serve a request."""


class LLMServiceError(RAGError):
    """Raised after Groq retries are exhausted."""


class ConfigurationError(RAGError):
    """Raised when a required runtime setting is absent."""


def register_exception_handlers(app: FastAPI) -> None:
    """Register JSON handlers for expected application failures.

    Args:
        app: FastAPI application instance.
    """

    @app.exception_handler(InvalidDocumentError)
    async def invalid_document_handler(
        request: Request, exc: InvalidDocumentError
    ) -> JSONResponse:
        logger.warning(
            "invalid_document", extra={"path": request.url.path, "error": str(exc)}
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )

    @app.exception_handler(VectorStoreUnavailableError)
    async def vector_store_handler(
        request: Request, exc: VectorStoreUnavailableError
    ) -> JSONResponse:
        logger.error(
            "qdrant_unavailable", extra={"path": request.url.path, "error": str(exc)}
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": str(exc)},
        )

    @app.exception_handler(LLMServiceError)
    async def llm_handler(request: Request, exc: LLMServiceError) -> JSONResponse:
        logger.error(
            "llm_unavailable", extra={"path": request.url.path, "error": str(exc)}
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY, content={"detail": str(exc)}
        )

    @app.exception_handler(ConfigurationError)
    async def configuration_handler(
        request: Request, exc: ConfigurationError
    ) -> JSONResponse:
        logger.error(
            "configuration_error", extra={"path": request.url.path, "error": str(exc)}
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": str(exc)},
        )
