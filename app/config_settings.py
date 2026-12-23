"""Environment-driven application configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated settings loaded from environment variables."""

    app_name: str = "Document RAG Assistant API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_base_url: str = "http://api:8000"

    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "documents"
    qdrant_timeout_seconds: int = 10
    vector_size: int = 384

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: Path = Path("/opt/models")
    embedding_batch_size: int = 32
    embedding_device: str = "cpu"
    embedding_local_files_only: bool = True
    embedding_query_prefix: str = (
        "Represent this sentence for searching relevant passages: "
    )

    chunk_size: int = 800
    chunk_overlap: int = 120
    recursive_separators: tuple[str, ...] = ("\n\n", "\n", ". ", " ", "")

    retrieval_top_k: int = 5
    retrieval_score_threshold: float | None = None

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 60.0
    groq_max_retries: int = 4
    groq_retry_min_seconds: float = 1.0
    groq_retry_max_seconds: float = 10.0
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1200

    data_dir: Path = Path("data")
    upload_dir: Path = Path("data/uploads")
    import_dir: Path = Path("imports")
    max_upload_bytes: int = 25 * 1024 * 1024
    allowed_extensions: frozenset[str] = frozenset({".pdf", ".txt", ".md", ".docx"})
    request_timeout_seconds: float = 120.0
    stream_media_type: str = "text/event-stream"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_chunking(self) -> "Settings":
        """Ensure chunk overlap is smaller than chunk size.

        Returns:
            The validated settings object.

        Raises:
            ValueError: If chunking or vector settings are invalid.
        """
        if self.chunk_size <= 0 or self.chunk_overlap < 0:
            raise ValueError(
                "chunk_size must be positive and chunk_overlap non-negative"
            )
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        if self.vector_size != 384:
            raise ValueError("BAAI/bge-small-en-v1.5 requires VECTOR_SIZE=384")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance.

    Returns:
        Cached application settings.
    """
    return Settings()
