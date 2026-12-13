"""Recorte, variantes e armazenamento local da imagem de perfil.

O servidor nunca confia no ``Content-Type`` nem no nome do arquivo: a imagem é
aberta pelo Pillow e o formato real precisa ser JPEG, PNG ou WebP. O recorte é
sempre quadrado e centralizado; as três variantes WebP (64, 128 e 512 px) ficam
em um diretório configurável, sob uma versão UUID gerada pelo servidor. O banco
guarda só a versão, que invalida o cache e compõe o ETag da entrega.
"""

from __future__ import annotations

import io
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.usuarios.models import User
from backend.error import NotFoundError, PayloadTooLargeError, UnprocessableEntityError

TAMANHOS = (64, 128, 512)
MAX_BYTES = 2 * 1024 * 1024
MAX_DIMENSAO = 8192
MAX_AREA = 40_000_000
_FORMATOS = {"JPEG", "PNG", "WEBP"}

_IMAGEM_NAO_ENCONTRADA = "Imagem de perfil não encontrada"


def validar_tamanho(tamanho: int) -> int:
    """Aceita apenas as variantes geradas no upload."""
    if tamanho not in TAMANHOS:
        raise UnprocessableEntityError("Tamanho de imagem não suportado. Use 64, 128 ou 512.")
    return tamanho


def gerar_variantes(raw: bytes) -> dict[int, bytes]:
    """Valida a imagem recebida e devolve as variantes WebP recortadas no centro."""
    if not raw:
        raise UnprocessableEntityError("O arquivo de imagem está vazio")
    try:
        with Image.open(io.BytesIO(raw)) as imagem:
            if imagem.format not in _FORMATOS:
                raise UnprocessableEntityError(
                    "Formato de imagem não suportado. Envie um arquivo JPEG, PNG ou WebP."
                )
            largura, altura = imagem.size
            if (
                largura <= 0
                or altura <= 0
                or largura > MAX_DIMENSAO
                or altura > MAX_DIMENSAO
                or largura * altura > MAX_AREA
            ):
                raise UnprocessableEntityError("A imagem tem dimensões acima do limite")
            imagem.load()
            quadrada = _recorte_central(imagem)
            return {tamanho: _codificar_webp(quadrada, tamanho) for tamanho in TAMANHOS}
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise UnprocessableEntityError(
            "Não foi possível ler a imagem. Envie um arquivo JPEG, PNG ou WebP válido."
        ) from exc


def _recorte_central(imagem: Image.Image) -> Image.Image:
    convertida = imagem.convert("RGBA") if "A" in imagem.getbands() else imagem.convert("RGB")
    largura, altura = convertida.size
    lado = min(largura, altura)
    esquerda = (largura - lado) // 2
    topo = (altura - lado) // 2
    return convertida.crop((esquerda, topo, esquerda + lado, topo + lado))


def _codificar_webp(quadrada: Image.Image, tamanho: int) -> bytes:
    buffer = io.BytesIO()
    quadrada.resize((tamanho, tamanho), Image.Resampling.LANCZOS).save(
        buffer, format="WEBP", quality=82, method=6
    )
    return buffer.getvalue()


class ImagemDePerfilStorage:
    """Grava e lê as variantes WebP em um diretório local configurável."""

    def __init__(self, directory: str | Path) -> None:
        self._directory = Path(directory)

    def salvar(self, versao: str, variantes: dict[int, bytes]) -> None:
        pasta = self._pasta(versao)
        pasta.mkdir(parents=True, exist_ok=True)
        for tamanho, conteudo in variantes.items():
            alvo = pasta / f"{tamanho}.webp"
            temporario = alvo.with_name(f".{alvo.name}.{uuid.uuid4().hex}.tmp")
            try:
                temporario.write_bytes(conteudo)
                os.replace(temporario, alvo)
            except OSError:
                temporario.unlink(missing_ok=True)
                raise

    def ler(self, versao: str, tamanho: int) -> bytes:
        try:
            return (self._pasta(versao) / f"{tamanho}.webp").read_bytes()
        except OSError as exc:
            raise NotFoundError(_IMAGEM_NAO_ENCONTRADA) from exc

    def remover(self, versao: str) -> None:
        pasta = self._pasta(versao)
        for tamanho in TAMANHOS:
            (pasta / f"{tamanho}.webp").unlink(missing_ok=True)
        try:
            pasta.rmdir()
        except OSError:
            pass

    def _pasta(self, versao: str) -> Path:
        try:
            canonical = str(uuid.UUID(versao))
        except (ValueError, AttributeError, TypeError) as exc:
            raise NotFoundError(_IMAGEM_NAO_ENCONTRADA) from exc
        if canonical != versao:
            raise NotFoundError(_IMAGEM_NAO_ENCONTRADA)
        return self._directory / canonical


class ImagemDePerfilManager:
    """Mantém a imagem de perfil da conta em sincronia com o armazenamento."""

    async def salvar(
        self,
        session: AsyncSession,
        user: User,
        raw: bytes,
        storage: ImagemDePerfilStorage,
    ) -> None:
        if len(raw) > MAX_BYTES:
            raise PayloadTooLargeError("A imagem de perfil deve ter no máximo 2 MB")
        variantes = gerar_variantes(raw)
        versao = uuid.uuid4()
        storage.salvar(str(versao), variantes)
        anterior = user.imagem_id
        user.imagem_id = versao
        user.imagem_atualizada_em = datetime.now(UTC)
        session.add(user)
        try:
            await session.commit()
        except Exception:
            storage.remover(str(versao))
            raise
        await session.refresh(user)
        if anterior is not None and anterior != versao:
            storage.remover(str(anterior))

    async def remover(
        self,
        session: AsyncSession,
        user: User,
        storage: ImagemDePerfilStorage,
    ) -> None:
        anterior = user.imagem_id
        user.imagem_id = None
        user.imagem_atualizada_em = None
        session.add(user)
        await session.commit()
        await session.refresh(user)
        if anterior is not None:
            storage.remover(str(anterior))

    def ler(self, user: User, storage: ImagemDePerfilStorage, tamanho: int) -> bytes:
        if user.imagem_id is None:
            raise NotFoundError(_IMAGEM_NAO_ENCONTRADA)
        return storage.ler(str(user.imagem_id), tamanho)


imagem_de_perfil_manager = ImagemDePerfilManager()
