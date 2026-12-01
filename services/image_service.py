"""Secure image validation and temporary storage service for RESQ-TRACE AI."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import time
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

SAFE_STORED_FILENAME_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|png)$")

FORMAT_TO_MIME: dict[str, str] = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
}


class ImageValidationError(Exception):
    """Raised when an uploaded image fails security or format validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


_CLEANUP_LAST_RUN: dict[Path, float] = {}
_CLEANUP_MIN_INTERVAL_SECONDS = 60.0


def ensure_upload_dir(upload_dir: str | Path) -> Path:
    """Create and return the resolved temporary upload directory."""
    path = Path(upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def cleanup_expired_uploads(upload_dir: Path, ttl_seconds: int) -> int:
    """Remove temporary upload files older than ttl_seconds using os.scandir."""
    if ttl_seconds <= 0 or not upload_dir.exists():
        return 0

    now = time.time()
    removed = 0
    try:
        with os.scandir(upload_dir) as entries:
            for entry in entries:
                if not SAFE_STORED_FILENAME_RE.fullmatch(entry.name):
                    continue
                try:
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    if now - entry.stat(follow_symlinks=False).st_mtime > ttl_seconds:
                        os.unlink(entry.path)
                        removed += 1
                except OSError:
                    continue
    except OSError:
        return removed
    return removed


def _decode_and_validate_image(
    raw_bytes: bytes,
    allowed_formats: frozenset[str],
    max_pixels: int,
) -> dict[str, Any]:
    """Verify binary image payload with Pillow and extract safe metadata."""
    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(BytesIO(raw_bytes)) as probe:
            detected_format = (probe.format or "").upper()
            probe.verify()

        if detected_format not in allowed_formats:
            raise ImageValidationError(
                "Unsupported image format. Only valid JPG and PNG images are permitted.",
                status_code=400,
            )

        with Image.open(BytesIO(raw_bytes)) as img:
            img.load()
            orientation = img.getexif().get(274, 1)
            oriented = ImageOps.exif_transpose(img) if orientation != 1 else img
            width, height = oriented.size
            color_mode = oriented.mode
    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image dimensions exceed safe processing limits.",
            status_code=400,
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            "Invalid or corrupted image file. Upload a valid JPG or PNG image.",
            status_code=400,
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels

    if width <= 0 or height <= 0:
        raise ImageValidationError("Image must have positive dimensions.", status_code=400)

    return {
        "format": detected_format,
        "mime_type": FORMAT_TO_MIME[detected_format],
        "width": width,
        "height": height,
        "color_mode": color_mode,
    }


def validate_and_store_image(
    file_storage: FileStorage | None,
    upload_dir: str | Path,
    max_bytes: int,
    allowed_formats: frozenset[str],
    format_to_ext: dict[str, str],
    max_pixels: int = 25_000_000,
    ttl_seconds: int = 3600,
) -> dict[str, Any]:
    """Validate an uploaded image via Pillow and persist it under a random name."""
    if file_storage is None or not file_storage.filename or not file_storage.filename.strip():
        raise ImageValidationError("No image file was provided.", status_code=400)

    try:
        file_storage.stream.seek(0)
    except (OSError, AttributeError):
        pass

    # Read up to max_bytes + 1 to enforce size limits even without Content-Length.
    raw_bytes = file_storage.stream.read(max_bytes + 1)
    if not raw_bytes:
        raise ImageValidationError("Uploaded file is empty.", status_code=400)

    if len(raw_bytes) > max_bytes:
        raise ImageValidationError(
            f"Image exceeds the maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=413,
        )

    metadata = _decode_and_validate_image(
        raw_bytes=raw_bytes,
        allowed_formats=allowed_formats,
        max_pixels=max_pixels,
    )

    extension = format_to_ext.get(metadata["format"])
    if not extension:
        raise ImageValidationError("Unsupported image format.", status_code=400)

    base_dir = ensure_upload_dir(upload_dir)
    now = time.monotonic()
    if now - _CLEANUP_LAST_RUN.get(base_dir, 0.0) >= _CLEANUP_MIN_INTERVAL_SECONDS:
        _CLEANUP_LAST_RUN[base_dir] = now
        cleanup_expired_uploads(base_dir, ttl_seconds)

    stored_filename = f"{secrets.token_hex(16)}{extension}"
    target_path = (base_dir / stored_filename).resolve()
    if not target_path.is_relative_to(base_dir):
        raise ImageValidationError("Invalid storage destination.", status_code=400)

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(target_path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw_bytes)
    except Exception:
        target_path.unlink(missing_ok=True)
        raise

    return {
        "stored_filename": stored_filename,
        "format": metadata["format"],
        "mime_type": metadata["mime_type"],
        "width": metadata["width"],
        "height": metadata["height"],
        "color_mode": metadata["color_mode"],
        "size_bytes": len(raw_bytes),
        "sha256_prefix": hashlib.sha256(raw_bytes).hexdigest()[:16],
        "analysis_status": "pending_model_connection",
        "analysis_note": (
            "Image verified with Pillow and staged in temporary storage. "
            "AI object detection is not yet connected."
        ),
    }


def resolve_safe_upload_path(upload_dir: str | Path, filename: str) -> Path:
    """Resolve a stored upload filename strictly inside upload_dir."""
    if not SAFE_STORED_FILENAME_RE.fullmatch(filename):
        raise ValueError("Invalid filename format.")

    base_dir = ensure_upload_dir(upload_dir)
    candidate = (base_dir / filename).resolve()
    if not candidate.is_relative_to(base_dir):
        raise ValueError("Path traversal attempt blocked.")
    if not candidate.is_file():
        raise FileNotFoundError("Staged image not found.")
    return candidate


def delete_staged_upload(upload_dir: str | Path, filename: str) -> bool:
    """Safely delete a staged temporary image if present."""
    candidate = resolve_safe_upload_path(upload_dir, filename)
    candidate.unlink(missing_ok=True)
    return True
