"""Validação das imagens recebidas do companion.

O cliente envia JPEG/PNG; o servidor nunca confia no ``Content-Type`` nem no
nome do arquivo. A assinatura binária é conferida e as dimensões são extraídas
diretamente do cabeçalho para evitar imagens corrompidas ou bombs de dimensão.
"""

from __future__ import annotations

MAX_IMAGE_DIMENSION = 16384

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_JPEG_SOF_MARKERS = {
    0xC0,
    0xC1,
    0xC2,
    0xC3,
    0xC5,
    0xC6,
    0xC7,
    0xC9,
    0xCA,
    0xCB,
    0xCD,
    0xCE,
    0xCF,
}


class InvalidImageError(ValueError):
    """Imagem inválida, corrompida ou acima dos limites aceitos."""


def inspect_image(raw: bytes) -> tuple[str, int, int]:
    """Retorna ``(content_type, width, height)`` ou lança ``InvalidImageError``."""
    if not raw:
        raise InvalidImageError("Arquivo de imagem vazio")

    if raw.startswith(_PNG_SIGNATURE):
        width, height = _inspect_png(raw)
        content_type = "image/png"
    elif raw.startswith(b"\xff\xd8\xff"):
        width, height = _inspect_jpeg(raw)
        content_type = "image/jpeg"
    else:
        raise InvalidImageError("Formato de imagem não suportado")

    if width <= 0 or height <= 0:
        raise InvalidImageError("Dimensões de imagem inválidas")
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise InvalidImageError("Imagem com dimensões acima do limite")
    if width * height > 64_000_000:
        raise InvalidImageError("Imagem com área acima do limite")

    return content_type, width, height


def _inspect_png(raw: bytes) -> tuple[int, int]:
    if len(raw) < 33 or raw[12:16] != b"IHDR":
        raise InvalidImageError("Cabeçalho PNG inválido")
    width = int.from_bytes(raw[16:20], "big")
    height = int.from_bytes(raw[20:24], "big")
    return width, height


def _inspect_jpeg(raw: bytes) -> tuple[int, int]:
    index = 2
    total = len(raw)
    while index + 4 <= total:
        if raw[index] != 0xFF:
            index += 1
            continue

        marker = raw[index + 1]
        index += 2

        if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            continue

        if index + 2 > total:
            break

        segment_length = int.from_bytes(raw[index : index + 2], "big")
        if segment_length < 2 or index + segment_length > total:
            break

        if marker in _JPEG_SOF_MARKERS:
            if segment_length < 7:
                break
            height = int.from_bytes(raw[index + 3 : index + 5], "big")
            width = int.from_bytes(raw[index + 5 : index + 7], "big")
            return width, height

        if marker == 0xDA:  # início dos dados comprimidos, sem SOF encontrado
            break

        index += segment_length

    raise InvalidImageError("Cabeçalho JPEG inválido")
