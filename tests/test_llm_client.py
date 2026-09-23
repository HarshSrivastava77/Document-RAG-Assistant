"""Tests for the Groq adapter."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.config_settings import Settings
from app.core.llm_client import GroqLLMClient


@pytest.mark.asyncio
async def test_generate_uses_configured_model_and_returns_usage(
    settings: Settings,
) -> None:
    """The Groq adapter maps SDK output and token usage."""
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Grounded answer."))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3, total_tokens=13),
    )
    client = MagicMock()
    client.chat.completions.create = AsyncMock(return_value=response)
    llm = GroqLLMClient(settings, client=client)

    result = await llm.generate("Context and question")

    assert result.answer == "Grounded answer."
    assert result.total_tokens == 13
    assert (
        client.chat.completions.create.await_args.kwargs["model"] == settings.groq_model
    )
