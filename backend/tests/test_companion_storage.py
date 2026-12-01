import base64
import os
import uuid
from pathlib import Path

import pytest

from backend.domains.companion.media import InvalidImageError, inspect_image
from backend.domains.companion.storage import (
    ScreenshotStorage,
    ScreenshotStorageError,
    decode_encryption_key,
)

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
KEY = base64.b64encode(b"unit-test-screenshot-key-32-byte").decode()


def test_decode_encryption_key():
    assert len(decode_encryption_key(KEY)) == 32

    with pytest.raises(ScreenshotStorageError, match="base64"):
        decode_encryption_key("não-é-base64")

    with pytest.raises(ScreenshotStorageError, match="32 bytes"):
        decode_encryption_key(base64.b64encode(b"short").decode())


def test_storage_roundtrip_encrypts_and_deletes(tmp_path: Path):
    storage = ScreenshotStorage(tmp_path / "captures", KEY)
    storage_key = str(uuid.uuid4())

    storage.save(storage_key, PNG_BYTES)
    path = storage.directory / storage_key[:2] / storage_key
    envelope = path.read_bytes()

    assert envelope.startswith(b"ULSS1")
    assert PNG_BYTES not in envelope
    assert oct(path.stat().st_mode & 0o777) == oct(0o600)
    assert storage.read(storage_key) == PNG_BYTES

    storage.delete(storage_key)
    assert not path.exists()
    storage.delete(storage_key)


def test_storage_rejects_invalid_keys_and_corruption(tmp_path: Path):
    storage = ScreenshotStorage(tmp_path / "captures", KEY)

    for key in ["../escape", "", str(uuid.uuid4()).upper(), "not-a-uuid"]:
        with pytest.raises(ScreenshotStorageError, match="armazenamento"):
            storage.save(key, PNG_BYTES)

    missing = str(uuid.uuid4())
    with pytest.raises(ScreenshotStorageError, match="não encontrada"):
        storage.read(missing)

    corrupt = str(uuid.uuid4())
    target = storage.directory / corrupt[:2] / corrupt
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"ULSS1broken")
    with pytest.raises(ScreenshotStorageError, match="corrompido"):
        storage.read(corrupt)

    target.write_bytes(b"ULSS1" + os.urandom(12) + os.urandom(32))
    with pytest.raises(ScreenshotStorageError, match="descriptografar"):
        storage.read(corrupt)


def test_storage_save_failure_cleans_temporary_file(tmp_path: Path, monkeypatch):
    storage = ScreenshotStorage(tmp_path / "captures", KEY)
    storage_key = str(uuid.uuid4())

    def broken_replace(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken_replace)
    with pytest.raises(OSError, match="disk full"):
        storage.save(storage_key, PNG_BYTES)

    target_dir = storage.directory / storage_key[:2]
    assert list(target_dir.iterdir()) == []


def test_png_dimensions():
    assert inspect_image(PNG_BYTES) == ("image/png", 1, 1)

    oversized = bytearray(PNG_BYTES)
    oversized[16:20] = (16385).to_bytes(4, "big")
    with pytest.raises(InvalidImageError, match="dimensões"):
        inspect_image(bytes(oversized))

    huge_area = bytearray(PNG_BYTES)
    huge_area[16:20] = (9000).to_bytes(4, "big")
    huge_area[20:24] = (9000).to_bytes(4, "big")
    with pytest.raises(InvalidImageError, match="área"):
        inspect_image(bytes(huge_area))


def test_jpeg_dimensions_and_errors():
    sof0 = (
        b"\xff\xd8"
        b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xc0\x00\x11\x08\x00\x20\x00\x40\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"
        b"\xff\xd9"
    )
    assert inspect_image(sof0) == ("image/jpeg", 64, 32)

    # Segmento com comprimento inválido.
    with pytest.raises(InvalidImageError):
        inspect_image(b"\xff\xd8\xff\xe0\x00\x01")

    # JPEG truncado antes do SOF.
    with pytest.raises(InvalidImageError):
        inspect_image(b"\xff\xd8\xff\xe0\x00\x10")

    with pytest.raises(InvalidImageError, match="vazio"):
        inspect_image(b"")

    with pytest.raises(InvalidImageError, match="não suportado"):
        inspect_image(b"GIF89a")

    with pytest.raises(InvalidImageError, match="Cabeçalho PNG"):
        inspect_image(b"\x89PNG\r\n\x1a\n" + b"\0" * 40)
