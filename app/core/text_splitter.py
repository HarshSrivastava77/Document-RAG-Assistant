"""Metadata-preserving recursive character splitter."""

from uuid import NAMESPACE_URL, uuid5

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config_settings import Settings
from app.schemas import LoadedDocument, TextChunk


class TextSplitter:
    """Split loaded pages into overlapping chunks."""

    def __init__(self, settings: Settings) -> None:
        """Initialize the recursive splitter.

        Args:
            settings: Application settings.
        """
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=list(settings.recursive_separators),
            length_function=len,
        )

    def split(self, documents: list[LoadedDocument]) -> list[TextChunk]:
        """Split pages and assign stable content-derived point IDs.

        Args:
            documents: Extracted logical pages.

        Returns:
            Ordered chunks with metadata.
        """
        chunks: list[TextChunk] = []
        chunk_index = 0
        for document in documents:
            for text in self._splitter.split_text(document.text):
                identity = (
                    f"{document.content_hash}:{document.page}:{chunk_index}:{text}"
                )
                chunks.append(
                    TextChunk(
                        point_id=str(uuid5(NAMESPACE_URL, identity)),
                        text=text,
                        source=document.source,
                        page=document.page,
                        chunk_index=chunk_index,
                        content_hash=document.content_hash,
                    )
                )
                chunk_index += 1
        return chunks
