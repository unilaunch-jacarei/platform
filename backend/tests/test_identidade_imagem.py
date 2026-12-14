"""Identidade pública do Kanban e das Notificações expõe a versão da imagem de perfil."""

import io
from pathlib import Path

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

PASSWORD = "SenhaDaIdentidade12345"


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
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def registrar(client: AsyncClient, email: str, nome: str) -> str:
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


async def user_id_for(client: AsyncClient, email: str) -> str:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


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


async def criar_quadro(client: AsyncClient, token: str, title: str = "Identidade") -> dict:
    response = await client.post("/api/v1/boards", headers=auth(token), json={"title": title})
    assert response.status_code == 201, response.text
    return response.json()


async def adicionar_membro(client: AsyncClient, token: str, board_id: str, user_id: str) -> dict:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=auth(token),
        json={"user_id": user_id, "role": "member"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def criar_tarefa(
    client: AsyncClient, token: str, column_id: str, assignee_id: str, title: str = "Tarefa"
) -> dict:
    response = await client.post(
        "/api/v1/boards/tasks",
        headers=auth(token),
        json={"column_id": column_id, "title": title, "assignee_id": assignee_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_quadro_expoe_a_versao_da_imagem_dos_membros(cliente: AsyncClient) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    versao = await enviar_foto(cliente, dona)
    await registrar(cliente, "sem-foto@example.com", "Sem Foto")
    board = await criar_quadro(cliente, dona)
    await adicionar_membro(
        cliente, dona, board["id"], await user_id_for(cliente, "sem-foto@example.com")
    )

    resposta = await cliente.get("/api/v1/boards", headers=auth(dona))
    assert resposta.status_code == 200, resposta.text
    quadros = resposta.json()
    membros = quadros[0]["members"]
    por_email = {membro["user"]["email"]: membro["user"] for membro in membros}

    assert por_email["dona@example.com"]["imagem"]["versao"] == versao
    assert por_email["sem-foto@example.com"]["imagem"] is None


async def test_detalhe_da_tarefa_expoe_a_versao_da_imagem_do_responsavel(
    cliente: AsyncClient,
) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    versao = await enviar_foto(cliente, dona)
    dona_id = await user_id_for(cliente, "dona@example.com")
    board = await criar_quadro(cliente, dona)
    tarefa = await criar_tarefa(cliente, dona, board["columns"][0]["id"], dona_id)

    resposta = await cliente.get(f"/api/v1/boards/tasks/{tarefa['id']}", headers=auth(dona))
    assert resposta.status_code == 200, resposta.text
    detail = resposta.json()

    assert detail["assignee"]["imagem"]["versao"] == versao


async def test_detalhe_da_tarefa_sem_responsavel_nao_expoe_imagem(cliente: AsyncClient) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    await enviar_foto(cliente, dona)
    board = await criar_quadro(cliente, dona)
    resposta_tarefa = await cliente.post(
        "/api/v1/boards/tasks",
        headers=auth(dona),
        json={"column_id": board["columns"][0]["id"], "title": "Sem dono"},
    )
    assert resposta_tarefa.status_code == 201, resposta_tarefa.text

    resposta = await cliente.get(
        f"/api/v1/boards/tasks/{resposta_tarefa.json()['id']}", headers=auth(dona)
    )
    assert resposta.status_code == 200, resposta.text

    assert resposta.json()["assignee"] is None


async def test_comentario_de_tarefa_expoe_a_versao_da_imagem_do_autor(
    cliente: AsyncClient,
) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    versao = await enviar_foto(cliente, dona)
    board = await criar_quadro(cliente, dona)
    resposta_tarefa = await cliente.post(
        "/api/v1/boards/tasks",
        headers=auth(dona),
        json={"column_id": board["columns"][0]["id"], "title": "Comentar"},
    )
    assert resposta_tarefa.status_code == 201, resposta_tarefa.text
    tarefa_id = resposta_tarefa.json()["id"]

    comentario = await cliente.post(
        f"/api/v1/boards/tasks/{tarefa_id}/comments",
        headers=auth(dona),
        json={"content": "Primeiro comentário"},
    )
    assert comentario.status_code == 201, comentario.text
    assert comentario.json()["author"]["imagem"]["versao"] == versao

    listagem = await cliente.get(f"/api/v1/boards/tasks/{tarefa_id}/comments", headers=auth(dona))
    assert listagem.status_code == 200, listagem.text
    assert listagem.json()[0]["author"]["imagem"]["versao"] == versao


async def test_comentario_de_tarefa_sem_foto_nao_expoe_imagem(cliente: AsyncClient) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    board = await criar_quadro(cliente, dona)
    resposta_tarefa = await cliente.post(
        "/api/v1/boards/tasks",
        headers=auth(dona),
        json={"column_id": board["columns"][0]["id"], "title": "Sem foto"},
    )
    assert resposta_tarefa.status_code == 201, resposta_tarefa.text

    comentario = await cliente.post(
        f"/api/v1/boards/tasks/{resposta_tarefa.json()['id']}/comments",
        headers=auth(dona),
        json={"content": "Ainda sem foto"},
    )
    assert comentario.status_code == 201, comentario.text

    assert comentario.json()["author"]["imagem"] is None


async def test_notificacao_expoe_a_versao_da_imagem_do_autor_da_acao(
    cliente: AsyncClient,
) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    versao = await enviar_foto(cliente, dona)
    membro = await registrar(cliente, "membro@example.com", "Membro")
    membro_id = await user_id_for(cliente, "membro@example.com")
    board = await criar_quadro(cliente, dona)
    await adicionar_membro(cliente, dona, board["id"], membro_id)
    await criar_tarefa(cliente, dona, board["columns"][0]["id"], membro_id, title="Revisar")

    resposta = await cliente.get("/api/v1/notificacoes", headers=auth(membro))
    assert resposta.status_code == 200, resposta.text
    item = resposta.json()["items"][0]

    assert item["type"] == "task_assigned"
    assert item["actor"]["imagem"]["versao"] == versao


async def test_atividade_expoe_a_versao_da_imagem_do_ator(cliente: AsyncClient) -> None:
    dona = await registrar(cliente, "dona@example.com", "Dona do Quadro")
    versao = await enviar_foto(cliente, dona)
    board = await criar_quadro(cliente, dona)
    resposta_tarefa = await cliente.post(
        "/api/v1/boards/tasks",
        headers=auth(dona),
        json={"column_id": board["columns"][0]["id"], "title": "Atividade"},
    )
    assert resposta_tarefa.status_code == 201, resposta_tarefa.text
    tarefa_id = resposta_tarefa.json()["id"]

    comentario = await cliente.post(
        f"/api/v1/boards/tasks/{tarefa_id}/comments",
        headers=auth(dona),
        json={"content": "Registro da atividade"},
    )
    assert comentario.status_code == 201, comentario.text

    resposta = await cliente.get(f"/api/v1/boards/tasks/{tarefa_id}/activity", headers=auth(dona))
    assert resposta.status_code == 200, resposta.text
    item = resposta.json()["items"][0]

    assert item["kind"] == "comment"
    assert item["actor"]["imagem"]["versao"] == versao
