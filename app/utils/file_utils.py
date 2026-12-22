"""File discovery, validation, hashing, and upload persistence."""

import hashlib
from pathlib import Path

from fastapi import UploadFile

from app.config_settings import Settings
from app.utils.exception_handler import InvalidDocumentError


def hash_bytes(content: bytes) -> str:
    """Calculate a SHA-256 digest.

    Args:
        content: Raw file bytes.

    Returns:
        Lowercase hexadecimal digest.
    """
    return hashlib.sha256(content).hexdigest()


def discover_documents(folder: Path, settings: Settings) -> list[Path]:
    """Find supported files below a folder.

    Args:
        folder: Folder to inspect recursively.
        settings: Application settings.

    Returns:
        Sorted supported file paths.

    Raises:
        InvalidDocumentError: If the folder does not exist.
    """
    resolved = folder.expanduser().resolve()
    if not resolved.is_dir():
        raise InvalidDocumentError(f"Folder does not exist: {folder}")
    return sorted(
        path
        for path in resolved.rglob("*")
        if path.is_file() and path.suffix.lower() in settings.allowed_extensions
    )


def validate_document_path(path: Path, settings: Settings) -> Path:
    """Validate a local document path and size.

    Args:
        path: Candidate path.
        settings: Application settings.

    Returns:
        Resolved valid path.

    Raises:
        InvalidDocumentError: If the file is invalid.
    """
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise InvalidDocumentError(f"File does not exist: {path}")
    if resolved.suffix.lower() not in settings.allowed_extensions:
        raise InvalidDocumentError(f"Unsupported file type: {resolved.suffix}")
    if resolved.stat().st_size > settings.max_upload_bytes:
        raise InvalidDocumentError(
            f"File exceeds {settings.max_upload_bytes} bytes: {resolved.name}"
        )
    return resolved


async def persist_upload(upload: UploadFile, settings: Settings) -> Path:
    """Persist a validated upload under the configured upload folder.

    Args:
        upload: Incoming FastAPI upload.
        settings: Application settings.

    Returns:
        Path to the persisted file.

    Raises:
        InvalidDocumentError: If the filename, extension, or size is invalid.
    """
    filename = Path(upload.filename or "").name
    if not filename or Path(filename).suffix.lower() not in settings.allowed_extensions:
        raise InvalidDocumentError(f"Unsupported upload: {filename or 'unnamed file'}")
    content = await upload.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise InvalidDocumentError(
            f"File exceeds {settings.max_upload_bytes} bytes: {filename}"
        )
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    digest = hash_bytes(content)
    destination = settings.upload_dir / digest[:16] / filename
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return destination


class FileIntakeService:
    """Convert HTTP ingestion inputs into validated local paths."""

    def __init__(self, settings: Settings) -> None:
        """Initialize the intake service.

        Args:
            settings: Application settings.
        """
        self._settings = settings

    async def prepare(
        self,
        folder_path: str | None,
        uploads: list[UploadFile] | None,
    ) -> list[Path]:
        """Resolve folder and upload inputs.

        Args:
            folder_path: Optional API-container-local folder.
            uploads: Optional uploaded files.

        Returns:
            Validated paths ready for ingestion.

        Raises:
            InvalidDocumentError: If no supported input is provided.
        """
        paths = self._discover_imports(folder_path) if folder_path else []
        for upload in uploads or []:
            paths.append(await persist_upload(upload, self._settings))
        if not paths:
            raise InvalidDocumentError(
                "Provide folder_path or at least one supported file"
            )
        return paths

    def _discover_imports(self, folder_path: str) -> list[Path]:
        """Find documents in a folder the API is allowed to read.

        Args:
            folder_path: Folder inside the configured import directory.

        Returns:
            Supported file paths.

        Raises:
            InvalidDocumentError: If the folder is outside the import directory.
        """
        allowed = self._settings.import_dir.resolve()
        folder = Path(folder_path).resolve()
        if not folder.is_relative_to(allowed):
            raise InvalidDocumentError(f"folder_path must be inside {allowed}")
        return [
            path
            for path in discover_documents(folder, self._settings)
            if path.resolve().is_relative_to(allowed)
        ]
