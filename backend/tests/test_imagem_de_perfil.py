import io
import uuid
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaImagem12345"
LIMITE = 2 * 1024 * 1024


@pytest_asyncio.fixture
async def cliente(tmp_path: Path):
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
        PROFILE_IMAGE_DIR=str(tmp_path / "imagens-de-perfil"),
    )
    engine = create_async_engine(settings.async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    app = create_app()

    async def override_get_db():
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.settings = settings
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


async def registrar(client: AsyncClient, email: str = "foto@example.com") -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": "Pessoa da Foto"},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def codificar(imagem: Image.Image, formato: str) -> bytes:
    buffer = io.BytesIO()
    imagem.save(buffer, format=formato)
    return buffer.getvalue()


def foto(largura: int = 640, altura: int = 480, formato: str = "PNG") -> bytes:
    return codificar(Image.new("RGB", (largura, altura), (43, 106, 214)), formato)


def envio(conteudo: bytes, nome: str = "foto.png", tipo: str = "image/png") -> dict:
    return {"file": (nome, conteudo, tipo)}


async def enviar(client: AsyncClient, token: str, conteudo: bytes, **kwargs) -> object:
    return await client.post(
        "/api/v1/usuarios/me/imagem",
        files=envio(conteudo, **kwargs),
        headers=auth(token),
    )


async def test_rotas_de_imagem_exigem_autenticacao(cliente: AsyncClient) -> None:
    upload = await cliente.post("/api/v1/usuarios/me/imagem", files=envio(foto()))
    assert upload.status_code == 401

    entrega = await cliente.get("/api/v1/usuarios/me/imagem/64")
    assert entrega.status_code == 401

    remocao = await cliente.delete("/api/v1/usuarios/me/imagem")
    assert remocao.status_code == 401


async def test_perfil_sem_foto_devolve_imagem_nula(cliente: AsyncClient) -> None:
    token = await registrar(cliente)

    perfil = await cliente.get("/api/v1/usuarios/me/perfil", headers=auth(token))

    assert perfil.status_code == 200, perfil.text
    assert perfil.json()["imagem"] is None


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
async def test_upload_aceita_jpeg_png_e_webp(cliente: AsyncClient, formato: str) -> None:
    token = await registrar(cliente, f"formato-{formato.lower()}@example.com")

    response = await enviar(cliente, token, foto(formato=formato))

    assert response.status_code == 200, response.text
    imagem = response.json()["imagem"]
    assert imagem is not None
    assert imagem["versao"]
    for tamanho in (64, 128, 512):
        entrega = await cliente.get(f"/api/v1/usuarios/me/imagem/{tamanho}", headers=auth(token))
        assert entrega.status_code == 200, entrega.text
        assert entrega.headers["content-type"] == "image/webp"
        with Image.open(io.BytesIO(entrega.content)) as variante:
            assert variante.format == "WEBP"
            assert variante.size == (tamanho, tamanho)


async def test_upload_recorta_o_centro_em_quadrado(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "recorte@example.com")
    imagem = Image.new("RGB", (300, 100), (24, 196, 96))
    for x in range(75):
        for y in range(100):
            imagem.putpixel((x, y), (220, 32, 32))
            imagem.putpixel((299 - x, y), (220, 32, 32))

    response = await enviar(cliente, token, codificar(imagem, "PNG"))

    assert response.status_code == 200, response.text
    entrega = await cliente.get("/api/v1/usuarios/me/imagem/64", headers=auth(token))
    with Image.open(io.BytesIO(entrega.content)) as variante:
        cores = variante.convert("RGB").getcolors(maxcolors=256)
    assert cores is not None
    for _, (vermelho, verde, _azul) in cores:
        assert verde > 150 and vermelho < 80  # só o quadrado central verde, sem as faixas vermelhas


async def test_upload_recusa_formato_invalido(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "formato-invalido@example.com")
    gif = codificar(Image.new("RGB", (32, 32), (10, 10, 10)), "GIF")

    response = await enviar(cliente, token, gif, nome="animacao.gif", tipo="image/gif")

    assert response.status_code == 422, response.text
    assert "formato" in response.json()["error"].lower()


async def test_upload_recusa_arquivo_que_nao_e_imagem(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "texto@example.com")

    response = await enviar(cliente, token, b"isto nao e uma imagem", nome="foto.png")

    assert response.status_code == 422, response.text


async def test_upload_recusa_imagem_acima_do_limite(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "grande@example.com")

    response = await enviar(cliente, token, b"\x89PNG\r\n\x1a\n" + b"0" * LIMITE)

    assert response.status_code == 413, response.text
    assert "2 MB" in response.json()["error"]


async def test_entrega_usa_cache_longo_e_etag(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "cache@example.com")
    assert (await enviar(cliente, token, foto())).status_code == 200

    primeira = await cliente.get("/api/v1/usuarios/me/imagem/128", headers=auth(token))
    assert primeira.status_code == 200
    etag = primeira.headers["etag"]
    assert etag
    cache = primeira.headers["cache-control"]
    assert cache.startswith("private")
    assert "max-age=31536000" in cache
    assert primeira.headers["x-content-type-options"] == "nosniff"

    confirmacao = await cliente.get(
        "/api/v1/usuarios/me/imagem/128",
        headers={**auth(token), "If-None-Match": etag},
    )
    assert confirmacao.status_code == 304
    assert confirmacao.content == b""


async def test_entrega_de_tamanho_desconhecido_e_recusada(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "tamanho@example.com")
    assert (await enviar(cliente, token, foto())).status_code == 200

    response = await cliente.get("/api/v1/usuarios/me/imagem/256", headers=auth(token))

    assert response.status_code == 422


async def test_entrega_sem_foto_e_404(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "sem-foto@example.com")

    response = await cliente.get("/api/v1/usuarios/me/imagem/64", headers=auth(token))

    assert response.status_code == 404


async def test_troca_de_foto_gera_nova_versao_e_remove_a_anterior(
    cliente: AsyncClient, tmp_path: Path
) -> None:
    token = await registrar(cliente, "troca@example.com")
    primeira = await enviar(cliente, token, foto(formato="PNG"))
    segunda = await enviar(cliente, token, foto(formato="JPEG"))

    assert primeira.status_code == 200, primeira.text
    assert segunda.status_code == 200, segunda.text
    versao_antiga = primeira.json()["imagem"]["versao"]
    versao_nova = segunda.json()["imagem"]["versao"]
    assert versao_antiga != versao_nova

    armazenados = list((tmp_path / "imagens-de-perfil").rglob("*.webp"))
    assert len(armazenados) == 3
    assert all(versao_nova in arquivo.as_posix() for arquivo in armazenados)

    entrega = await cliente.get("/api/v1/usuarios/me/imagem/64", headers=auth(token))
    assert entrega.status_code == 200


async def test_remocao_volta_ao_estado_sem_foto(cliente: AsyncClient, tmp_path: Path) -> None:
    token = await registrar(cliente, "remocao@example.com")
    assert (await enviar(cliente, token, foto())).status_code == 200

    response = await cliente.delete("/api/v1/usuarios/me/imagem", headers=auth(token))

    assert response.status_code == 204
    entrega = await cliente.get("/api/v1/usuarios/me/imagem/64", headers=auth(token))
    assert entrega.status_code == 404
    perfil = await cliente.get("/api/v1/usuarios/me/perfil", headers=auth(token))
    assert perfil.json()["imagem"] is None
    assert not list((tmp_path / "imagens-de-perfil").rglob("*.webp"))

    sem_foto = await cliente.delete("/api/v1/usuarios/me/imagem", headers=auth(token))
    assert sem_foto.status_code == 204


async def test_imagem_fica_vinculada_a_conta(cliente: AsyncClient) -> None:
    alice = await registrar(cliente, "alice-foto@example.com")
    bob = await registrar(cliente, "bob-foto@example.com")
    assert (await enviar(cliente, alice, foto())).status_code == 200

    bob_perfil = await cliente.get("/api/v1/usuarios/me/perfil", headers=auth(bob))
    assert bob_perfil.json()["imagem"] is None

    bob_entrega = await cliente.get("/api/v1/usuarios/me/imagem/64", headers=auth(bob))
    assert bob_entrega.status_code == 404

    alice_perfil = await cliente.get("/api/v1/usuarios/me/perfil", headers=auth(alice))
    assert alice_perfil.json()["imagem"]["versao"]

    async with cliente.session_factory() as session:
        usuario = await session.scalar(select(User).where(User.email == "alice-foto@example.com"))
        assert usuario is not None
        assert usuario.imagem_id is not None
        assert isinstance(uuid.UUID(str(usuario.imagem_id)), uuid.UUID)


async def test_sessao_expoe_a_versao_da_imagem(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "sessao-imagem@example.com")

    upload = await enviar(cliente, token, foto())
    assert upload.status_code == 200, upload.text
    versao = upload.json()["imagem"]["versao"]

    sessao = await cliente.get("/api/v1/usuarios/me", headers=auth(token))
    assert sessao.status_code == 200, sessao.text
    assert sessao.json()["imagem"]["versao"] == versao
