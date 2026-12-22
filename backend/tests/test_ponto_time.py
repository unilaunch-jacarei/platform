"""Tempo do Ponto por Projeto (Métricas do Projeto, #176).

O endpoint agrega ``time_entries.duration_seconds`` do Projeto (fonte "ponto")
e nunca soma o tempo do Companion (ADR 0001). Espelha
``test_companion_time.py``: cada fonte tem sua própria superfície rotulada.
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
from backend.domains.ponto.models import TimeEntry
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app


@pytest_asyncio.fixture
async def ponto_time_client(tmp_path):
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


def _entry_row(board_id: str, user_id: str, seconds: int, *, open_: bool = False) -> TimeEntry:
    started = datetime.now(UTC) - timedelta(seconds=seconds)
    return TimeEntry(
        board_id=uuid.UUID(board_id),
        user_id=uuid.UUID(user_id),
        started_at=started,
        ended_at=None if open_ else datetime.now(UTC),
        duration_seconds=0 if open_ else seconds,
    )


@pytest.mark.asyncio
async def test_ponto_time_requires_authentication(ponto_time_client: AsyncClient):
    scenario = await build_scenario(ponto_time_client)
    board_id = scenario["board"]["id"]
    response = await ponto_time_client.get(f"/api/v1/ponto/boards/{board_id}/ponto-time")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_ponto_time_aggregates_entries_by_board(ponto_time_client: AsyncClient):
    scenario = await build_scenario(ponto_time_client)
    board_id = scenario["board"]["id"]
    owner_id = await user_id_for(ponto_time_client, "owner@example.com")

    async with ponto_time_client.session_factory() as session:
        session.add_all(
            [
                _entry_row(board_id, scenario["dev_id"], 3600),
                _entry_row(board_id, owner_id, 1800),
            ]
        )
        await session.commit()

    response = await ponto_time_client.get(
        f"/api/v1/ponto/boards/{board_id}/ponto-time", headers=scenario["owner"]
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["board_id"] == board_id
    assert payload["source"] == "ponto"
    assert payload["total_duration_seconds"] == 5400
    assert payload["entries_count"] == 2


@pytest.mark.asyncio
async def test_ponto_time_ignores_companion_time(ponto_time_client: AsyncClient):
    scenario = await build_scenario(ponto_time_client)
    board_id = scenario["board"]["id"]
    task_id = scenario["task"]["id"]

    async with ponto_time_client.session_factory() as session:
        session.add(_entry_row(board_id, scenario["dev_id"], 600))
        # Sessão do Companion no mesmo Projeto: nunca entra no total do Ponto.
        session.add(
            WorkSession(
                task_id=uuid.UUID(task_id),
                board_id=uuid.UUID(board_id),
                user_id=uuid.UUID(scenario["dev_id"]),
                task_title="Implementar login",
                started_at=datetime.now(UTC) - timedelta(seconds=7200),
                last_heartbeat_at=datetime.now(UTC),
                ended_at=datetime.now(UTC),
                duration_seconds=7200,
            )
        )
        await session.commit()

    response = await ponto_time_client.get(
        f"/api/v1/ponto/boards/{board_id}/ponto-time", headers=scenario["viewer"]
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["source"] == "ponto"
    assert payload["total_duration_seconds"] == 600
    assert payload["entries_count"] == 1


@pytest.mark.asyncio
async def test_ponto_time_denies_non_members(ponto_time_client: AsyncClient):
    scenario = await build_scenario(ponto_time_client)
    board_id = scenario["board"]["id"]
    response = await ponto_time_client.get(
        f"/api/v1/ponto/boards/{board_id}/ponto-time", headers=scenario["outsider"]
    )
    assert response.status_code == 403

    unknown = await ponto_time_client.get(
        f"/api/v1/ponto/boards/{uuid.uuid4()}/ponto-time", headers=scenario["owner"]
    )
    assert unknown.status_code == 404
