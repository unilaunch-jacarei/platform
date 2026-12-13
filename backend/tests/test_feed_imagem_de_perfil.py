import io
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaDoFeed12345"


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
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def registrar(client: AsyncClient, email: str, nome: str = "Pessoa do Feed") -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": nome},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def foto() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), (43, 106, 214)).save(buffer, format="PNG")
    return buffer.getvalue()


async def enviar_foto(client: AsyncClient, token: str) -> str:
    response = await client.post(
        "/api/v1/usuarios/me/imagem",
        files={"file": ("foto.png", foto(), "image/png")},
        headers=auth(token),
    )
    assert response.status_code == 200, response.text
    return response.json()["imagem"]["versao"]


async def publicar(client: AsyncClient, token: str, conteudo: str = "Bom dia") -> dict:
    response = await client.post("/api/v1/posts", headers=auth(token), json={"content": conteudo})
    assert response.status_code == 201, response.text
    return response.json()


async def listar_feed(client: AsyncClient, token: str) -> list[dict]:
    response = await client.get("/api/v1/posts", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def comentar(client: AsyncClient, token: str, post_id: str, conteudo: str) -> dict:
    response = await client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=auth(token),
        json={"content": conteudo},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def responder(client: AsyncClient, token: str, post_id: str, comment_id: str) -> dict:
    response = await client.post(
        f"/api/v1/posts/{post_id}/comments/{comment_id}/reply",
        headers=auth(token),
        json={"content": "Concordo"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_feed_expoe_a_versao_da_imagem_do_autor_da_publicacao(
    cliente: AsyncClient,
) -> None:
    token = await registrar(cliente, "autora@example.com")
    versao = await enviar_foto(cliente, token)
    await publicar(cliente, token)

    itens = await listar_feed(cliente, token)

    autor = next(item["author"] for item in itens if item["content"] == "Bom dia")
    assert autor["imagem"]["versao"] == versao


async def test_feed_devolve_imagem_nula_quando_o_autor_nao_tem_foto(
    cliente: AsyncClient,
) -> None:
    token = await registrar(cliente, "sem-foto@example.com")
    await publicar(cliente, token, "Sem foto")

    itens = await listar_feed(cliente, token)

    autor = next(item["author"] for item in itens if item["content"] == "Sem foto")
    assert autor["imagem"] is None


async def test_comentario_e_resposta_expoem_a_versao_da_imagem(
    cliente: AsyncClient,
) -> None:
    autora = await registrar(cliente, "autora-conversa@example.com")
    comentarista = await registrar(cliente, "comentarista@example.com")
    versao_comentarista = await enviar_foto(cliente, comentarista)
    versao_autora = await enviar_foto(cliente, autora)
    post = await publicar(cliente, autora)
    comentario = await comentar(cliente, comentarista, post["id"], "Primeiro")
    resposta = await responder(cliente, autora, post["id"], comentario["id"])

    assert comentario["author"]["imagem"]["versao"] == versao_comentarista
    assert resposta["author"]["imagem"]["versao"] == versao_autora

    page = await cliente.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(autora))
    assert page.status_code == 200, page.text
    lido = page.json()["items"][0]
    assert lido["author"]["imagem"]["versao"] == versao_comentarista
    assert lido["replies"][0]["author"]["imagem"]["versao"] == versao_autora


async def test_entrega_a_variante_da_imagem_de_outro_autor(cliente: AsyncClient) -> None:
    autora = await registrar(cliente, "entrega@example.com")
    leitora = await registrar(cliente, "leitora@example.com")
    versao = await enviar_foto(cliente, autora)

    entrega = await cliente.get(f"/api/v1/usuarios/imagem/{versao}/128", headers=auth(leitora))

    assert entrega.status_code == 200, entrega.text
    assert entrega.headers["content-type"] == "image/webp"
    assert entrega.headers["x-content-type-options"] == "nosniff"
    assert versao in entrega.headers["etag"]
    with Image.open(io.BytesIO(entrega.content)) as variante:
        assert variante.format == "WEBP"
        assert variante.size == (128, 128)


async def test_entrega_da_imagem_exige_autenticacao(cliente: AsyncClient) -> None:
    autora = await registrar(cliente, "sem-sessao@example.com")
    versao = await enviar_foto(cliente, autora)

    entrega = await cliente.get(f"/api/v1/usuarios/imagem/{versao}/64")

    assert entrega.status_code == 401


async def test_entrega_recusa_versao_desconhecida_ou_malformada(
    cliente: AsyncClient,
) -> None:
    token = await registrar(cliente, "versao@example.com")

    desconhecida = await cliente.get(
        f"/api/v1/usuarios/imagem/{'f' * 8}-0000-4000-8000-{'0' * 12}/64",
        headers=auth(token),
    )
    malformada = await cliente.get("/api/v1/usuarios/imagem/nao-e-uuid/64", headers=auth(token))

    assert desconhecida.status_code == 404
    assert malformada.status_code == 404
    assert desconhecida.json()["error"]


async def test_entrega_recusa_tamanho_fora_das_variantes(cliente: AsyncClient) -> None:
    token = await registrar(cliente, "tamanho-feed@example.com")
    versao = await enviar_foto(cliente, token)

    response = await cliente.get(f"/api/v1/usuarios/imagem/{versao}/256", headers=auth(token))

    assert response.status_code == 422
