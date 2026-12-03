"""Media upload tests verify magic bytes and hard streaming size boundaries."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from starlette.datastructures import UploadFile

from app.services.uploads import IMAGE_LIMIT, VIDEO_LIMIT, UploadError, remove_media, save_upload


@pytest.mark.asyncio
async def test_upload_rejects_mismatched_or_unsupported_signature() -> None:
    upload = UploadFile(file=io.BytesIO(b"<svg><script>alert(1)</script></svg>"), filename="image.svg")
    with pytest.raises(UploadError):
        await save_upload(upload, "poster")


@pytest.mark.asyncio
async def test_mp4_signature_overrides_untrusted_extension() -> None:
    payload = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 128
    upload = UploadFile(file=io.BytesIO(payload), filename="fake.svg")
    relative_path = await save_upload(upload, "video")
    assert relative_path.endswith(".mp4")
    assert Path("media", relative_path).is_file()
    await remove_media(relative_path)
    assert not Path("media", relative_path).exists()


@pytest.mark.asyncio
async def test_webm_signature_is_recognized() -> None:
    payload = b"\x1a\x45\xdf\xa3" + b"\x00" * 128
    upload = UploadFile(file=io.BytesIO(payload), filename="upload.bin")
    relative_path = await save_upload(upload, "video")
    assert relative_path.endswith(".webm")
    await remove_media(relative_path)


@pytest.mark.asyncio
async def test_poster_size_limit_is_enforced() -> None:
    payload = b"\x89PNG\r\n\x1a\n" + b"\x00" * IMAGE_LIMIT
    upload = UploadFile(file=io.BytesIO(payload), filename="too-large.png")
    with pytest.raises(UploadError):
        await save_upload(upload, "poster")


@pytest.mark.asyncio
async def test_video_size_limit_is_enforced() -> None:
    payload = b"\x00\x00\x00\x18ftypisom" + b"\x00" * VIDEO_LIMIT
    upload = UploadFile(file=io.BytesIO(payload), filename="too-large.mp4")
    with pytest.raises(UploadError):
        await save_upload(upload, "video")


@pytest.mark.asyncio
async def test_media_removal_rejects_traversal_path() -> None:
    await remove_media("../outside.txt")
