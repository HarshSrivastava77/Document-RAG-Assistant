"""Retrying Groq chat completion adapter."""

import logging
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

from groq import (
    APIConnectionError,
    APITimeoutError,
    AsyncGroq,
    InternalServerError,
    RateLimitError,
)
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config_settings import Settings
from app.schemas import LLMResult
from app.utils.exception_handler import ConfigurationError, LLMServiceError

logger = logging.getLogger(__name__)
RETRYABLE_GROQ_ERRORS = (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)


class GroqLLMClient:
    """Generate grounded answers through the official Groq SDK."""

    def __init__(self, settings: Settings, client: AsyncGroq | None = None) -> None:
        """Initialize the Groq adapter.

        Args:
            settings: Application settings.
            client: Optional mocked or configured SDK client.
        """
        self._settings = settings
        self._client = client

    def _get_client(self) -> AsyncGroq:
        """Return a configured SDK client.

        Returns:
            Async Groq client.

        Raises:
            ConfigurationError: If GROQ_API_KEY is missing.
        """
        if self._client is not None:
            return self._client
        if not self._settings.groq_api_key:
            raise ConfigurationError("GROQ_API_KEY is required for query requests")
        self._client = AsyncGroq(
            api_key=self._settings.groq_api_key,
            timeout=self._settings.groq_timeout_seconds,
        )
        return self._client

    def _retrying(self) -> AsyncRetrying:
        """Create the configured retry policy.

        Returns:
            Tenacity asynchronous retry controller.
        """
        return AsyncRetrying(
            stop=stop_after_attempt(self._settings.groq_max_retries),
            wait=wait_exponential(
                min=self._settings.groq_retry_min_seconds,
                max=self._settings.groq_retry_max_seconds,
            ),
            retry=retry_if_exception_type(RETRYABLE_GROQ_ERRORS),
            reraise=True,
        )

    async def generate(self, prompt: str) -> LLMResult:
        """Generate a complete answer with retries.

        Args:
            prompt: Grounded prompt.

        Returns:
            Answer and token usage.

        Raises:
            LLMServiceError: If retries are exhausted.
        """
        started = perf_counter()
        try:
            response: Any = None
            async for attempt in self._retrying():
                with attempt:
                    response = await self._get_client().chat.completions.create(
                        model=self._settings.groq_model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=self._settings.llm_temperature,
                        max_completion_tokens=self._settings.llm_max_tokens,
                    )
            if response is None:
                raise LLMServiceError("Groq returned no response")
        except RETRYABLE_GROQ_ERRORS as exc:
            raise LLMServiceError(f"Groq request failed after retries: {exc}") from exc
        usage = response.usage
        logger.info(
            "llm_completed",
            extra={
                "latency_ms": round((perf_counter() - started) * 1000, 2),
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "total_tokens": getattr(usage, "total_tokens", None),
            },
        )
        return LLMResult(
            answer=response.choices[0].message.content or "",
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
        )

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        """Stream answer tokens after retrying stream creation.

        Args:
            prompt: Grounded prompt.

        Yields:
            Incremental answer text.

        Raises:
            LLMServiceError: If stream creation retries are exhausted.
        """
        started = perf_counter()
        try:
            response: Any = None
            async for attempt in self._retrying():
                with attempt:
                    response = await self._get_client().chat.completions.create(
                        model=self._settings.groq_model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=self._settings.llm_temperature,
                        max_completion_tokens=self._settings.llm_max_tokens,
                        stream=True,
                    )
            if response is None:
                raise LLMServiceError("Groq returned no stream")
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                if getattr(chunk, "usage", None):
                    logger.info(
                        "llm_stream_usage",
                        extra={
                            "prompt_tokens": chunk.usage.prompt_tokens,
                            "completion_tokens": chunk.usage.completion_tokens,
                            "total_tokens": chunk.usage.total_tokens,
                        },
                    )
        except RETRYABLE_GROQ_ERRORS as exc:
            raise LLMServiceError(f"Groq stream failed after retries: {exc}") from exc
        finally:
            logger.info(
                "llm_stream_completed",
                extra={"latency_ms": round((perf_counter() - started) * 1000, 2)},
            )

    async def close(self) -> None:
        """Close the Groq HTTP client if it was created."""
        if self._client is not None:
            await self._client.close()
