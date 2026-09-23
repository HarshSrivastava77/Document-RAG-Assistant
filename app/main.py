"""FastAPI application factory and resource lifespan."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api_routes import router
from app.config_settings import Settings, get_settings
from app.core.document_loader import DocumentLoader
from app.core.embedding_service import EmbeddingService
from app.core.llm_client import GroqLLMClient
from app.core.prompt_builder import PromptBuilder
from app.core.rag_pipeline import RAGPipeline
from app.core.retriever import Retriever
from app.core.text_splitter import TextSplitter
from app.core.vector_store import VectorStore
from app.logger_setup import configure_logging
from app.utils.exception_handler import (
    VectorStoreUnavailableError,
    register_exception_handlers,
)
from app.utils.file_utils import FileIntakeService

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"


def build_pipeline(settings: Settings) -> RAGPipeline:
    """Construct the production service graph.

    Args:
        settings: Application settings.

    Returns:
        Fully configured RAG pipeline.
    """
    loader = DocumentLoader(settings)
    splitter = TextSplitter(settings)
    embeddings = EmbeddingService(settings)
    vector_store = VectorStore(settings)
    retriever = Retriever(settings, embeddings, vector_store)
    return RAGPipeline(
        settings=settings,
        loader=loader,
        splitter=splitter,
        embeddings=embeddings,
        vector_store=vector_store,
        retriever=retriever,
        prompt_builder=PromptBuilder(),
        llm=GroqLLMClient(settings),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create a configured FastAPI application.

    Args:
        settings: Optional settings override for tests.

    Returns:
        FastAPI application.
    """
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        app.state.file_intake = FileIntakeService(resolved_settings)
        app.state.pipeline = build_pipeline(resolved_settings)
        try:
            await app.state.pipeline.initialize()
        except VectorStoreUnavailableError as exc:
            logger.warning("qdrant_startup_degraded", extra={"error": str(exc)})
        logger.info(
            "application_started", extra={"version": resolved_settings.app_version}
        )
        yield
        await app.state.pipeline.close()
        logger.info("application_stopped")

    application = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )
    application.include_router(router)
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/", include_in_schema=False)
    async def frontend() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    register_exception_handlers(application)
    return application


app = create_app()
