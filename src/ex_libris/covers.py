"""Cover image download and local file storage.

Images are saved to a local directory (configurable via ``COVERS_DIR``
environment variable; default: ``covers/`` relative to the working directory).

The ``download_cover`` function is intentionally non-fatal: network or I/O
failures are logged as warnings and the caller receives ``None``, so books
can still be created without a locally-stored cover.
"""

import hashlib
import logging
import os
from pathlib import Path
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


def get_covers_dir() -> Path:
    """Return the directory where cover images are stored.

    Reads the ``COVERS_DIR`` environment variable; falls back to ``covers/``
    relative to the current working directory.
    """
    return Path(os.environ.get("COVERS_DIR", "covers"))


def _guess_suffix(url: str) -> str:
    """Return a file extension inferred from the URL path."""
    path = url.lower().split("?")[0]
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if path.endswith(ext):
            return ext
    return ".jpg"


def download_cover(url: str, covers_dir: Optional[Path] = None) -> Optional[str]:
    """Download a cover image from *url* and save it to the covers directory.

    The filename is derived from a SHA-256 hash of the URL so the same image
    is never downloaded twice.

    Returns the filename (not the full path) on success, or ``None`` on
    failure (the failure is logged but not re-raised).
    """
    directory = covers_dir or get_covers_dir()
    directory.mkdir(parents=True, exist_ok=True)

    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    filename = f"{url_hash}{_guess_suffix(url)}"
    dest = directory / filename

    if dest.exists():
        return filename

    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
        dest.write_bytes(response.content)
        logger.info("Saved cover image: %s", filename)
        return filename
    except Exception:
        logger.warning("Failed to download cover from %s", url, exc_info=True)
        return None


def delete_cover(filename: str, covers_dir: Optional[Path] = None) -> None:
    """Delete a locally-stored cover image file.

    Silently ignores the case where the file does not exist.
    """
    directory = covers_dir or get_covers_dir()
    path = directory / filename
    if path.exists():
        path.unlink()
        logger.info("Deleted cover image: %s", filename)
