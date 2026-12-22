"""Tempo do Companion por Tarefa (Métricas do Projeto, #176).

O endpoint agrega ``work_sessions.duration_seconds`` por Tarefa do Projeto,
sem expor imagens (Evidências) e sem somar Ponto + Companion (ADR 0001).
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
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


@pytest_asyncio.fixture
async def companion_time_client(tmp_path):
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
        SCREENSHOT_DIR=str(tmp_path / "screenshots"),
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


async def register(client: AsyncClient, email: str) -> str:
    password = "RegularUserPassword123!"
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": password},
    )
    return login.json()["access_token"]


async def user_id_for(client: AsyncClient, email: str) -> str:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


async def build_scenario(client: AsyncClient) -> dict:
    owner_token = await register(client, "owner@example.com")
    dev_token = await register(client, "dev@example.com")
    viewer_token = await register(client, "viewer@example.com")
    outsider_token = await register(client, "outsider@example.com")
    owner = {"Authorization": f"Bearer {owner_token}"}
    dev = {"Authorization": f"Bearer {dev_token}"}
    viewer = {"Authorization": f"Bearer {viewer_token}"}
    outsider = {"Authorization": f"Bearer {outsider_token}"}
    dev_id = await user_id_for(client, "dev@example.com")
    viewer_id = await user_id_for(client, "viewer@example.com")

    board_response = await client.post("/api/v1/boards", headers=owner, json={"title": "Produto X"})
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]
    for user_id, role in ((dev_id, "member"), (viewer_id, "viewer")):
        member = await client.post(
            f"/api/v1/boards/{board_id}/members",
            headers=owner,
            json={"user_id": user_id, "role": role},
        )
        assert member.status_code == 201

    in_progress = next(column for column in board["columns"] if column["status"] == "in_progress")
    task = await client.post(
        "/api/v1/boards/tasks",
        headers=owner,
        json={
            "column_id": in_progress["id"],
            "title": "Implementar login",
            "assignee_id": dev_id,
        },
    )
    assert task.status_code == 201, task.text
    return {
        "owner": owner,
        "dev": dev,
        "viewer": viewer,
        "outsider": outsider,
        "dev_id": dev_id,
        "board": board,
        "task": task.json(),
    }


def _session_row(board_id: str, task_id: str, user_id: str, seconds: int, *, open_: bool = False):
    started = datetime.now(UTC) - timedelta(seconds=seconds)
    return WorkSession(
        task_id=uuid.UUID(task_id),
        board_id=uuid.UUID(board_id),
        user_id=uuid.UUID(user_id),
        task_title="Implementar login",
        started_at=started,
        last_heartbeat_at=datetime.now(UTC),
        ended_at=None if open_ else datetime.now(UTC),
        duration_seconds=0 if open_ else seconds,
    )


@pytest.mark.asyncio
async def test_companion_time_requires_authentication(companion_time_client: AsyncClient):
    scenario = await build_scenario(companion_time_client)
    board_id = scenario["board"]["id"]
    response = await companion_time_client.get(f"/api/v1/boards/{board_id}/companion-time")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_companion_time_aggregates_sessions_by_task(companion_time_client: AsyncClient):
    scenario = await build_scenario(companion_time_client)
    board_id = scenario["board"]["id"]
    task_id = scenario["task"]["id"]

    async with companion_time_client.session_factory() as session:
        session.add_all(
            [
                _session_row(board_id, task_id, scenario["dev_id"], 3600),
                _session_row(board_id, task_id, scenario["dev_id"], 1800),
            ]
        )
        await session.commit()

    response = await companion_time_client.get(
        f"/api/v1/boards/{board_id}/companion-time", headers=scenario["owner"]
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["board_id"] == board_id
    assert payload["source"] == "companion"
    assert payload["total_duration_seconds"] == 5400
    assert len(payload["tasks"]) == 1
    group = payload["tasks"][0]
    assert group["task_id"] == task_id
    assert group["task_title"] == "Implementar login"
    assert group["duration_seconds"] == 5400
    assert group["sessions_count"] == 2
    # Sem evidências (capturas) na resposta: só tempo agregado por Tarefa.
    assert "screenshots" not in group


@pytest.mark.asyncio
async def test_companion_time_includes_open_session_and_ignores_ponto(
    companion_time_client: AsyncClient,
):
    scenario = await build_scenario(companion_time_client)
    board_id = scenario["board"]["id"]
    task_id = scenario["task"]["id"]

    async with companion_time_client.session_factory() as session:
        session.add(_session_row(board_id, task_id, scenario["dev_id"], 1, open_=True))
        await session.commit()

    # Ponto aberto no mesmo Projeto: não pode ser somado ao Companion (ADR 0001).
    started = await companion_time_client.post(
        "/api/v1/ponto/iniciar", headers=scenario["dev"], json={"board_id": board_id}
    )
    assert started.status_code == 201

    response = await companion_time_client.get(
        f"/api/v1/boards/{board_id}/companion-time", headers=scenario["viewer"]
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["source"] == "companion"
    group = payload["tasks"][0]
    assert group["task_id"] == task_id
    assert group["sessions_count"] == 1
    # A sessão aberta conta pelo tempo decorrido, nunca pelo Ponto.
    assert 0 < group["duration_seconds"] < 60 * 60
    assert payload["total_duration_seconds"] == group["duration_seconds"]


@pytest.mark.asyncio
async def test_companion_time_keeps_sessions_of_deleted_task(companion_time_client: AsyncClient):
    scenario = await build_scenario(companion_time_client)
    board_id = scenario["board"]["id"]
    task_id = scenario["task"]["id"]

    async with companion_time_client.session_factory() as session:
        session.add(_session_row(board_id, task_id, scenario["dev_id"], 900))
        await session.commit()

    deleted = await companion_time_client.delete(
        f"/api/v1/boards/tasks/{task_id}", headers=scenario["owner"]
    )
    assert deleted.status_code == 204

    response = await companion_time_client.get(
        f"/api/v1/boards/{board_id}/companion-time", headers=scenario["owner"]
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_duration_seconds"] == 900
    assert payload["tasks"][0]["task_id"] is None
    assert payload["tasks"][0]["task_title"] == "Implementar login"


@pytest.mark.asyncio
async def test_companion_time_denies_non_members(companion_time_client: AsyncClient):
    scenario = await build_scenario(companion_time_client)
    board_id = scenario["board"]["id"]
    response = await companion_time_client.get(
        f"/api/v1/boards/{board_id}/companion-time", headers=scenario["outsider"]
    )
    assert response.status_code == 403

    unknown = await companion_time_client.get(
        f"/api/v1/boards/{uuid.uuid4()}/companion-time", headers=scenario["owner"]
    )
    assert unknown.status_code == 404
