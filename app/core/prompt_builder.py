"""Grounded RAG prompt construction."""

from app.schemas import RetrievedChunk


class PromptBuilder:
    """Build a context-only answer prompt."""

    def build(self, question: str, chunks: list[RetrievedChunk]) -> str:
        """Build a numbered context prompt.

        Args:
            question: User question.
            chunks: Retrieved context passages.

        Returns:
            Complete model prompt.
        """
        context = "\n\n".join(
            f"[{index}] Source: {chunk.source}, page {chunk.page}\n{chunk.text}"
            for index, chunk in enumerate(chunks, start=1)
        )
        if not context:
            context = "No context was retrieved."
        return (
            "You are a precise retrieval-augmented assistant. Answer only from the "
            "provided context. Do not use outside knowledge. Cite supporting passages "
            "using bracketed context numbers such as [1]. If the context is insufficient, "
            "say exactly: I don't have enough information in the provided context.\n\n"
            f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
        )
