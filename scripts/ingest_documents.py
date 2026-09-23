"""Batch-ingest a local folder into the configured Qdrant collection."""

import argparse
import asyncio
from pathlib import Path

from app.config_settings import get_settings
from app.logger_setup import configure_logging
from app.main import build_pipeline
from app.utils.file_utils import discover_documents


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        Parsed CLI namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Folder containing PDF, TXT, MD, or DOCX files"
    )
    return parser.parse_args()


async def run(folder: Path) -> None:
    """Ingest all supported files below a folder.

    Args:
        folder: Input document folder.
    """
    settings = get_settings()
    configure_logging(settings.log_level)
    pipeline = build_pipeline(settings)
    try:
        result = await pipeline.ingest(discover_documents(folder, settings))
        print(result.model_dump_json(indent=2))
    finally:
        await pipeline.close()


def main() -> None:
    """Run the asynchronous ingestion command."""
    asyncio.run(run(parse_args().folder))


if __name__ == "__main__":
    main()
