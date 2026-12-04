"""Streaming media upload validation based on file signatures, never client MIME metadata."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import BACKEND_ROOT, settings

logger = logging.getLogger("aquaspa.uploads")
VIDEO_LIMIT = 50 * 1024 * 1024
IMAGE_LIMIT = 5 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


class UploadError(ValueError):
    """Uploaded content is unsupported or exceeds the configured size limit."""


def _detect_signature(header: bytes, kind: str) -> str:
    if kind == "video":
        if len(header) >= 12 and header[4:8] == b"ftyp":
            return ".mp4"
        if header.startswith(b"\x1a\x45\xdf\xa3"):
            return ".webm"
    if kind in {"poster", "image"}:
        if header.startswith(b"\xff\xd8\xff"):
            return ".jpg"
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            return ".png"
        if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            return ".webp"
    raise UploadError("Формат или сигнатура файла не поддерживаются")


def media_root() -> Path:
    configured = Path(settings.media_root).expanduser()
    root = (configured if configured.is_absolute() else BACKEND_ROOT / configured).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


async def save_upload(upload: UploadFile, kind: str) -> str:
    """Stream to a UUID filename with hard limits and signature-based extension."""

    if kind not in {"video", "poster", "image"}:
        raise UploadError("Тип загрузки должен быть image или video")

    limit = VIDEO_LIMIT if kind == "video" else IMAGE_LIMIT
    root = media_root()
    temporary_path = root / f".{uuid4().hex}.upload"
    stored_path: Path | None = None
    total = 0
    handle = await asyncio.to_thread(temporary_path.open, "xb")

    try:
        first_chunk = await upload.read(8192)
        if not first_chunk:
            raise UploadError("Файл пуст")
        extension = _detect_signature(first_chunk, kind)
        total += len(first_chunk)
        if total > limit:
            raise UploadError("Файл превышает допустимый размер")
        await asyncio.to_thread(handle.write, first_chunk)

        while True:
            chunk = await upload.read(CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise UploadError("Файл превышает допустимый размер")
            await asyncio.to_thread(handle.write, chunk)

        await asyncio.to_thread(handle.flush)
        await asyncio.to_thread(handle.close)
        stored_path = root / f"{uuid4().hex}{extension}"
        await asyncio.to_thread(temporary_path.replace, stored_path)
        return stored_path.name
    except BaseException:
        if not handle.closed:
            await asyncio.to_thread(handle.close)
        await asyncio.to_thread(temporary_path.unlink, missing_ok=True)
        if stored_path is not None:
            await asyncio.to_thread(stored_path.unlink, missing_ok=True)
        raise
    finally:
        await upload.close()


async def remove_media(relative_path: str | None) -> None:
    """Remove only a simple relative filename under the configured media directory."""

    if not relative_path:
        return
    candidate = Path(relative_path)
    if candidate.is_absolute() or len(candidate.parts) != 1 or candidate.name in {".", ".."}:
        logger.warning("refused_unsafe_media_path")
        return
    root = _media_root()
    target = (root / candidate.name).resolve()
    if target.parent != root:
        logger.warning("refused_unsafe_media_path")
        return
    await asyncio.to_thread(target.unlink, missing_ok=True)
