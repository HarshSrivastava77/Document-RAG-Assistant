"""Document format loaders."""

import logging
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.config_settings import Settings
from app.schemas import LoadedDocument
from app.utils.exception_handler import InvalidDocumentError
from app.utils.file_utils import hash_bytes, validate_document_path

logger = logging.getLogger(__name__)


class DocumentLoader:
    """Extract page-aware text from supported file formats."""

    def __init__(self, settings: Settings) -> None:
        """Initialize the loader.

        Args:
            settings: Application settings.
        """
        self._settings = settings

    def load(self, path: Path) -> list[LoadedDocument]:
        """Load a document into logical pages.

        Args:
            path: Document path.

        Returns:
            Non-empty extracted pages.

        Raises:
            InvalidDocumentError: If extraction fails or yields no text.
        """
        valid_path = validate_document_path(path, self._settings)
        content = valid_path.read_bytes()
        digest = hash_bytes(content)
        try:
            pages = self._extract(valid_path)
        except (OSError, ValueError, KeyError) as exc:
            raise InvalidDocumentError(
                f"Could not read {valid_path.name}: {exc}"
            ) from exc
        documents = [
            LoadedDocument(
                text=text.strip(),
                source=valid_path.name,
                page=page_number,
                content_hash=digest,
            )
            for page_number, text in pages
            if text.strip()
        ]
        if not documents:
            raise InvalidDocumentError(
                f"No extractable text found in {valid_path.name}"
            )
        logger.info(
            "document_loaded",
            extra={
                "source": valid_path.name,
                "pages": len(documents),
                "bytes": len(content),
            },
        )
        return documents

    def _extract(self, path: Path) -> list[tuple[int, str]]:
        """Dispatch extraction by extension.

        Args:
            path: Validated document path.

        Returns:
            Page number and text pairs.
        """
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            reader = PdfReader(path)
            return [
                (index + 1, page.extract_text() or "")
                for index, page in enumerate(reader.pages)
            ]
        if suffix == ".docx":
            document = Document(str(path))
            return [(1, "\n".join(paragraph.text for paragraph in document.paragraphs))]
        return [(1, path.read_text(encoding="utf-8", errors="replace"))]
