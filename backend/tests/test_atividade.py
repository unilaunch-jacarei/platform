import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.companion.models import WorkSession
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def atividade_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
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


async def register(client: AsyncClient, email: str) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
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


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_board(client: AsyncClient, token: str, title: str) -> tuple[str, dict]:
    response = await client.post("/api/v1/boards", json={"title": title}, headers=auth(token))
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["id"], payload


async def create_task(client: AsyncClient, token: str, column_id: str, title: str) -> dict:
    response = await client.post(
        "/api/v1/boards/tasks",
        json={"column_id": column_id, "title": title},
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_atividade_exige_autenticacao(atividade_client: AsyncClient) -> None:
    response = await atividade_client.get("/api/v1/atividade")
    assert response.status_code == 401


async def test_atividade_vazia_sem_sinais(atividade_client: AsyncClient) -> None:
    token = await register(atividade_client, "dev@example.com")
    response = await atividade_client.get("/api/v1/atividade", headers=auth(token))
    assert response.status_code == 200
    assert response.json() == {"items": []}


async def test_atividade_inclui_criacao_e_movimentacao_de_tarefa(
    atividade_client: AsyncClient,
) -> None:
    client = atividade_client
    owner = await register(client, "owner@example.com")
    dev = await register(client, "dev@example.com")
    dev_id = await user_id_for(client, "dev@example.com")

    board_id, board = await create_board(client, owner, "Projeto Alfa")
    await client.post(
        f"/api/v1/boards/{board_id}/members",
        json={"user_id": dev_id, "role": "member"},
        headers=auth(owner),
    )
    columns = {column["status"]: column for column in board["columns"]}
    task = await create_task(client, dev, columns["backlog"]["id"], "Configurar deploy")
    moved = await client.patch(
        f"/api/v1/boards/tasks/{task['id']}",
        json={"column_id": columns["in_progress"]["id"]},
        headers=auth(dev),
    )
    assert moved.status_code == 200, moved.text

    response = await client.get("/api/v1/atividade", headers=auth(owner))
    assert response.status_code == 200
    items = response.json()["items"]

    assert [item["action"] for item in items] == ["updated", "created"]
    latest = items[0]
    assert latest["board_id"] == board_id
    assert latest["board_title"] == "Projeto Alfa"
    assert latest["task_id"] == task["id"]
    assert latest["task_title"] == "Configurar deploy"
    assert latest["actor"]["nome"] == "dev"
    assert latest["actor"]["papel_conta"] == "desenvolvedor"
    assert "Em andamento" in latest["detail"]
    assert latest["source"] == "projeto"
    assert isinstance(latest["created_at"], str)

    created = items[1]
    assert created["action"] == "created"
    assert created["task_id"] == task["id"]


async def test_atividade_inclui_entrega(atividade_client: AsyncClient) -> None:
    client = atividade_client
    owner = await register(client, "owner@example.com")
    board_id, board = await create_board(client, owner, "Projeto Beta")
    columns = {column["status"]: column for column in board["columns"]}
    task = await create_task(client, owner, columns["backlog"]["id"], "Publicar site")
    moved = await client.patch(
        f"/api/v1/boards/tasks/{task['id']}",
        json={"column_id": columns["done"]["id"]},
        headers=auth(owner),
    )
    assert moved.status_code == 200, moved.text

    response = await client.get("/api/v1/atividade", headers=auth(owner))
    items = response.json()["items"]
    assert items[0]["action"] == "updated"
    assert items[0]["detail"] is not None and "Concluído" in items[0]["detail"]
    assert items[0]["board_id"] == board_id


async def test_atividade_inclui_ponto_e_companion_rotulados(atividade_client: AsyncClient) -> None:
    client = atividade_client
    owner = await register(client, "owner@example.com")
    board_id, board = await create_board(client, owner, "Projeto Gama")
    columns = {column["status"]: column for column in board["columns"]}
    task = await create_task(client, owner, columns["in_progress"]["id"], "Integrar API")

    started = await client.post(
        "/api/v1/ponto/iniciar", json={"board_id": board_id}, headers=auth(owner)
    )
    assert started.status_code == 201, started.text
    closed = await client.post("/api/v1/ponto/encerrar", headers=auth(owner))
    assert closed.status_code == 200, closed.text

    now = datetime.now(UTC)
    async with client.session_factory() as session:
        session.add(
            WorkSession(
                task_id=task["id"],
                board_id=board_id,
                user_id=uuid.UUID(await user_id_for(client, "owner@example.com")),
                task_title=task["title"],
                started_at=now - timedelta(hours=1),
                last_heartbeat_at=now,
                ended_at=now,
                duration_seconds=3600,
            )
        )
        await session.commit()

    response = await client.get("/api/v1/atividade", headers=auth(owner))
    assert response.status_code == 200
    items = response.json()["items"]

    sources = {item["source"] for item in items}
    assert {"ponto", "companion"} <= sources
    companion = next(item for item in items if item["source"] == "companion")
    assert companion["action"] == "session"
    assert companion["task_id"] == task["id"]
    assert companion["task_title"] == "Integrar API"
    assert companion["duration_seconds"] == 3600
    assert companion["board_id"] == board_id
    ponto = next(item for item in items if item["source"] == "ponto")
    assert ponto["action"] == "entry"
    assert ponto["board_id"] == board_id
    assert ponto["source"] == "ponto"


async def test_atividade_nao_vaza_sinais_de_projeto_alheio(
    atividade_client: AsyncClient,
) -> None:
    client = atividade_client
    owner = await register(client, "owner@example.com")
    outsider = await register(client, "outsider@example.com")
    other_owner = await register(client, "other@example.com")

    board_id, board = await create_board(client, owner, "Projeto Privado")
    columns = {column["status"]: column for column in board["columns"]}
    await create_task(client, owner, columns["backlog"]["id"], "Segredo")
    await client.post("/api/v1/ponto/iniciar", json={"board_id": board_id}, headers=auth(owner))

    for token in (outsider, other_owner):
        response = await client.get("/api/v1/atividade", headers=auth(token))
        assert response.status_code == 200
        assert response.json()["items"] == []

    response = await client.get("/api/v1/atividade", headers=auth(owner))
    assert {item["source"] for item in response.json()["items"]} == {"projeto", "ponto"}


async def test_atividade_respeita_limite_e_ordem(atividade_client: AsyncClient) -> None:
    client = atividade_client
    owner = await register(client, "owner@example.com")
    board_id, board = await create_board(client, owner, "Projeto Ordem")
    backlog = next(column for column in board["columns"] if column["status"] == "backlog")
    for index in range(4):
        await create_task(client, owner, backlog["id"], f"Tarefa {index}")

    response = await client.get("/api/v1/atividade?limit=2", headers=auth(owner))
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 2
    timestamps = [item["created_at"] for item in items]
    assert timestamps == sorted(timestamps, reverse=True)

    invalid = await client.get("/api/v1/atividade?limit=0", headers=auth(owner))
    assert invalid.status_code == 422


async def test_atividade_retorna_papel_conta_do_ator(atividade_client: AsyncClient) -> None:
    client = atividade_client
    owner = await register(client, "gerente@example.com")
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "gerente@example.com"))
        assert user is not None
        user.papel_conta = "gerente"
        await session.commit()

    _, board = await create_board(client, owner, "Projeto Papel")
    backlog = next(column for column in board["columns"] if column["status"] == "backlog")
    await create_task(client, owner, backlog["id"], "Definir escopo")

    response = await client.get("/api/v1/atividade", headers=auth(owner))
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["actor"]["papel_conta"] == "gerente"
