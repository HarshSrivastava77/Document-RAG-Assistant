"""Tests for grounded prompt construction."""

from app.core.prompt_builder import PromptBuilder
from app.schemas import RetrievedChunk


def test_prompt_numbers_context_and_requires_insufficient_answer() -> None:
    """Prompt labels context and constrains unsupported answers."""
    chunks = [
        RetrievedChunk(
            text="The warranty lasts two years.",
            source="manual.pdf",
            page=4,
            chunk_index=0,
            score=0.91,
        )
    ]

    prompt = PromptBuilder().build("How long is the warranty?", chunks)

    assert "[1] Source: manual.pdf, page 4" in prompt
    assert "only from the provided context" in prompt
    assert "I don't have enough information" in prompt
