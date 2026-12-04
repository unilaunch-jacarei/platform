"""Armazenamento local criptografado das capturas de tela.

Cada arquivo usa AES-256-GCM com nonce aleatório e cabeçalho versionado. O nome
é sempre um UUID gerado pelo servidor, o que elimina path traversal a partir de
metadados do cliente. Em produção o diretório deve estar em um volume
persistente e a chave deve vir de ``SCREENSHOT_ENCRYPTION_KEY``.
"""

from __future__ import annotations

import base64
import os
import uuid
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_MAGIC = b"ULSS1"
_ASSOCIATED_DATA = b"unilaunch-platform-screenshot-v1"
_NONCE_BYTES = 12
_KEY_BYTES = 32


class ScreenshotStorageError(RuntimeError):
    """Falha ao ler, escrever ou validar o armazenamento de capturas."""


def decode_encryption_key(value: str) -> bytes:
    """Decodifica uma chave base64 de 32 bytes usada pelo AES-256-GCM."""
    try:
        key = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as exc:
        raise ScreenshotStorageError("SCREENSHOT_ENCRYPTION_KEY não é base64 válido") from exc
    if len(key) != _KEY_BYTES:
        raise ScreenshotStorageError("SCREENSHOT_ENCRYPTION_KEY deve ter 32 bytes")
    return key


class ScreenshotStorage:
    """Grava e lê capturas criptografadas em disco."""

    def __init__(self, directory: str | Path, encryption_key: str) -> None:
        self._directory = Path(directory)
        self._key = decode_encryption_key(encryption_key)
        self._cipher = AESGCM(self._key)

    @property
    def directory(self) -> Path:
        return self._directory

    def save(self, storage_key: str, payload: bytes) -> None:
        """Criptografa e persiste a imagem, substituindo o arquivo atomicamente."""
        target = self._path_for(storage_key)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

        nonce = os.urandom(_NONCE_BYTES)
        ciphertext = self._cipher.encrypt(nonce, payload, _ASSOCIATED_DATA)
        envelope = _MAGIC + nonce + ciphertext

        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        file_descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            with os.fdopen(file_descriptor, "wb") as handle:
                handle.write(envelope)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    def read(self, storage_key: str) -> bytes:
        """Descriptografa uma captura. Lança ``ScreenshotStorageError`` se inválida."""
        target = self._path_for(storage_key)
        try:
            envelope = target.read_bytes()
        except OSError as exc:
            raise ScreenshotStorageError("Captura não encontrada no armazenamento") from exc

        minimum_size = len(_MAGIC) + _NONCE_BYTES + 16
        if len(envelope) < minimum_size or not envelope.startswith(_MAGIC):
            raise ScreenshotStorageError("Arquivo de captura corrompido")

        nonce = envelope[len(_MAGIC) : len(_MAGIC) + _NONCE_BYTES]
        ciphertext = envelope[len(_MAGIC) + _NONCE_BYTES :]
        try:
            return self._cipher.decrypt(nonce, ciphertext, _ASSOCIATED_DATA)
        except Exception as exc:
            raise ScreenshotStorageError("Não foi possível descriptografar a captura") from exc

    def delete(self, storage_key: str) -> None:
        """Remove uma captura, ignorando arquivos já ausentes."""
        self._path_for(storage_key).unlink(missing_ok=True)

    def _path_for(self, storage_key: str) -> Path:
        try:
            parsed = uuid.UUID(storage_key)
        except (ValueError, AttributeError, TypeError) as exc:
            raise ScreenshotStorageError("Nome de armazenamento inválido") from exc

        canonical = str(parsed)
        if canonical != storage_key:
            raise ScreenshotStorageError("Nome de armazenamento inválido")

        return self._directory / canonical[:2] / canonical
