import base64
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.companion.manager import companion_manager
from backend.domains.companion.models import Screenshot, WorkSession
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
DEV_KEY = "dW5pbGF1bmNoLWRldi1zY3JlZW5zaG90LWtleS0zMmI="


@pytest_asyncio.fixture
async def companion_client(tmp_path):
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
        SCREENSHOT_DIR=str(tmp_path / "screenshots"),
        SCREENSHOT_ENCRYPTION_KEY=DEV_KEY,
        SCREENSHOT_MAX_BYTES=64 * 1024,
        WORK_SESSION_STALE_SECONDS=300,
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


async def build_scenario(client: AsyncClient) -> dict[str, object]:
    owner_email = "owner@example.com"
    dev_email = "dev@example.com"
    viewer_email = "viewer@example.com"
    outsider_email = "outsider@example.com"
    owner_token = await register(client, owner_email)
    dev_token = await register(client, dev_email)
    viewer_token = await register(client, viewer_email)
    outsider_token = await register(client, outsider_email)
    owner = {"Authorization": f"Bearer {owner_token}"}
    dev = {"Authorization": f"Bearer {dev_token}"}
    viewer = {"Authorization": f"Bearer {viewer_token}"}
    outsider = {"Authorization": f"Bearer {outsider_token}"}

    dev_id = await user_id_for(client, dev_email)
    viewer_id = await user_id_for(client, viewer_email)
    outsider_id = await user_id_for(client, outsider_email)

    board_response = await client.post(
        "/api/v1/boards",
        headers=owner,
        json={"title": "Produto X", "description": "Sistema do cliente"},
    )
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

    columns = board["columns"]
    in_progress = next(column for column in columns if column["status"] == "in_progress")
    backlog = next(column for column in columns if column["status"] == "backlog")
    done = next(column for column in columns if column["status"] == "done")

    async def create_task(column_id: str, title: str, assignee_id: str | None) -> dict:
        response = await client.post(
            "/api/v1/boards/tasks",
            headers=owner,
            json={
                "column_id": column_id,
                "title": title,
                "assignee_id": assignee_id,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    task = await create_task(in_progress["id"], "Implementar login", dev_id)
    backlog_task = await create_task(backlog["id"], "Tarefa no backlog", dev_id)
    done_task = await create_task(done["id"], "Tarefa concluída", dev_id)
    unassigned_task = await create_task(in_progress["id"], "Sem responsável", None)

    return {
        "owner": owner,
        "dev": dev,
        "viewer": viewer,
        "outsider": outsider,
        "owner_email": owner_email,
        "dev_email": dev_email,
        "viewer_email": viewer_email,
        "outsider_email": outsider_email,
        "dev_id": dev_id,
        "viewer_id": viewer_id,
        "outsider_id": outsider_id,
        "board": board,
        "task": task,
        "backlog_task": backlog_task,
        "done_task": done_task,
        "unassigned_task": unassigned_task,
        "in_progress_column": in_progress,
        "backlog_column": backlog,
        "done_column": done,
    }


async def start_work(client: AsyncClient, headers: dict[str, str], task_id: str):
    return await client.post(
        "/api/v1/companion/sessions",
        headers=headers,
        json={"task_id": task_id},
    )


async def upload_capture(
    client: AsyncClient,
    headers: dict[str, str],
    session_id: str,
    *,
    capture_id: str | None = None,
    captured_at: str | None = None,
    raw: bytes = PNG_BYTES,
    filename: str = "capture.png",
    content_type: str = "image/png",
):
    return await client.post(
        f"/api/v1/companion/sessions/{session_id}/screenshots",
        headers=headers,
        data={
            "capture_id": capture_id or str(uuid.uuid4()),
            "captured_at": captured_at or datetime.now(UTC).isoformat(),
        },
        files={"file": (filename, raw, content_type)},
    )


@pytest.mark.asyncio
async def test_companion_requires_authentication(companion_client: AsyncClient):
    for method, path in [
        ("get", "/api/v1/companion/me"),
        ("get", "/api/v1/companion/projects"),
        ("get", "/api/v1/companion/tasks"),
        ("get", "/api/v1/companion/sessions/active"),
        ("get", "/api/v1/companion/hours"),
        ("get", "/api/v1/companion/hours/resumo"),
        ("get", "/api/v1/companion/sessions"),
        ("get", "/api/v1/companion/boards/00000000-0000-0000-0000-000000000000/hours"),
        ("post", "/api/v1/companion/sessions"),
        ("get", "/api/v1/boards/00000000-0000-0000-0000-000000000000/screenshots"),
        ("get", "/api/v1/screenshots/00000000-0000-0000-0000-000000000000"),
    ]:
        response = await getattr(companion_client, method)(path)
        assert response.status_code == 401, (path, response.text)


@pytest.mark.asyncio
async def test_companion_projects_and_in_progress_tasks(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)

    me = await companion_client.get("/api/v1/companion/me", headers=scenario["dev"])
    assert me.status_code == 200
    assert me.json()["email"] == "dev@example.com"

    projects = await companion_client.get("/api/v1/companion/projects", headers=scenario["dev"])
    assert projects.status_code == 200
    assert len(projects.json()) == 1
    project = projects.json()[0]
    assert project["title"] == "Produto X"
    assert project["role"] == "member"
    assert project["in_progress_task_count"] == 1

    tasks = await companion_client.get("/api/v1/companion/tasks", headers=scenario["dev"])
    assert tasks.status_code == 200
    assert [task["id"] for task in tasks.json()] == [scenario["task"]["id"]]
    assert tasks.json()[0]["board_title"] == "Produto X"
    assert tasks.json()[0]["column_name"] == "Em andamento"

    owner_projects = await companion_client.get(
        "/api/v1/companion/projects", headers=scenario["owner"]
    )
    assert owner_projects.json()[0]["role"] == "owner"
    assert owner_projects.json()[0]["in_progress_task_count"] == 0

    outsider_projects = await companion_client.get(
        "/api/v1/companion/projects", headers=scenario["outsider"]
    )
    assert outsider_projects.json() == []

    # Ao sair de "Em andamento", a tarefa deixa de aparecer no companion.
    moved = await companion_client.patch(
        f"/api/v1/boards/tasks/{scenario['task']['id']}",
        headers=scenario["owner"],
        json={"column_id": scenario["done_column"]["id"]},
    )
    assert moved.status_code == 200
    tasks_after = await companion_client.get("/api/v1/companion/tasks", headers=scenario["dev"])
    assert tasks_after.json() == []
    projects_after = await companion_client.get(
        "/api/v1/companion/projects", headers=scenario["dev"]
    )
    assert projects_after.json()[0]["in_progress_task_count"] == 0


@pytest.mark.asyncio
async def test_task_assignee_must_be_a_board_member(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)

    invalid_assign = await companion_client.patch(
        f"/api/v1/boards/tasks/{scenario['task']['id']}",
        headers=scenario["owner"],
        json={"assignee_id": scenario["outsider_id"]},
    )
    assert invalid_assign.status_code == 422
    assert "membro do quadro" in invalid_assign.json()["error"]

    invalid_create = await companion_client.post(
        "/api/v1/boards/tasks",
        headers=scenario["owner"],
        json={
            "column_id": scenario["in_progress_column"]["id"],
            "title": "Tarefa inválida",
            "assignee_id": scenario["outsider_id"],
        },
    )
    assert invalid_create.status_code == 422

    viewer_assign = await companion_client.patch(
        f"/api/v1/boards/tasks/{scenario['task']['id']}",
        headers=scenario["owner"],
        json={"assignee_id": scenario["viewer_id"]},
    )
    assert viewer_assign.status_code == 422
    assert "permissão de trabalho" in viewer_assign.json()["error"]

    assigned = await companion_client.patch(
        f"/api/v1/boards/tasks/{scenario['backlog_task']['id']}",
        headers=scenario["owner"],
        json={"assignee_id": scenario["dev_id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assignee_id"] == scenario["dev_id"]

    unassigned = await companion_client.patch(
        f"/api/v1/boards/tasks/{scenario['task']['id']}",
        headers=scenario["owner"],
        json={"assignee_id": None},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["assignee_id"] is None


@pytest.mark.asyncio
async def test_work_session_lifecycle(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)

    unassigned = await start_work(
        companion_client, scenario["dev"], scenario["unassigned_task"]["id"]
    )
    assert unassigned.status_code == 403

    backlog = await start_work(companion_client, scenario["dev"], scenario["backlog_task"]["id"])
    assert backlog.status_code == 409

    outsider = await start_work(companion_client, scenario["outsider"], scenario["task"]["id"])
    assert outsider.status_code == 403

    missing = await start_work(companion_client, scenario["dev"], str(uuid.uuid4()))
    assert missing.status_code == 404

    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert started.status_code == 201, started.text
    session = started.json()
    assert session["status"] == "active"
    assert session["task_title"] == "Implementar login"
    assert session["board_title"] == "Produto X"
    assert session["duration_seconds"] >= 0

    active = await companion_client.get(
        "/api/v1/companion/sessions/active", headers=scenario["dev"]
    )
    assert active.status_code == 200
    assert active.json()["id"] == session["id"]

    idempotent = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert idempotent.status_code == 201
    assert idempotent.json()["id"] == session["id"]

    second = await companion_client.post(
        "/api/v1/boards/tasks",
        headers=scenario["owner"],
        json={
            "column_id": scenario["in_progress_column"]["id"],
            "title": "Outra tarefa",
            "assignee_id": scenario["dev_id"],
        },
    )
    assert second.status_code == 201
    conflict = await start_work(companion_client, scenario["dev"], second.json()["id"])
    assert conflict.status_code == 409

    other_heartbeat = await companion_client.post(
        f"/api/v1/companion/sessions/{session['id']}/heartbeat",
        headers=scenario["outsider"],
    )
    assert other_heartbeat.status_code == 404
    other_stop = await companion_client.post(
        f"/api/v1/companion/sessions/{session['id']}/stop",
        headers=scenario["outsider"],
    )
    assert other_stop.status_code == 404

    heartbeat = await companion_client.post(
        f"/api/v1/companion/sessions/{session['id']}/heartbeat",
        headers=scenario["dev"],
    )
    assert heartbeat.status_code == 200
    assert heartbeat.json()["session"]["status"] == "active"
    assert heartbeat.json()["elapsed_seconds"] >= 0

    stopped = await companion_client.post(
        f"/api/v1/companion/sessions/{session['id']}/stop",
        headers=scenario["dev"],
    )
    assert stopped.status_code == 200
    assert stopped.json()["status"] == "finished"
    assert stopped.json()["ended_at"] is not None

    stopped_again = await companion_client.post(
        f"/api/v1/companion/sessions/{session['id']}/stop",
        headers=scenario["dev"],
    )
    assert stopped_again.status_code == 200
    assert stopped_again.json()["id"] == session["id"]
    assert stopped_again.json()["duration_seconds"] == stopped.json()["duration_seconds"]

    active_after = await companion_client.get(
        "/api/v1/companion/sessions/active", headers=scenario["dev"]
    )
    assert active_after.json() is None


@pytest.mark.asyncio
async def test_stale_sessions_are_capped_at_last_heartbeat(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    session_id = started.json()["id"]

    async with companion_client.session_factory() as session:
        work_session = await session.scalar(
            select(WorkSession).where(WorkSession.id == uuid.UUID(session_id))
        )
        assert work_session is not None
        work_session.started_at = datetime.now(UTC) - timedelta(minutes=20)
        work_session.last_heartbeat_at = datetime.now(UTC) - timedelta(minutes=10)
        await session.commit()

    active = await companion_client.get(
        "/api/v1/companion/sessions/active", headers=scenario["dev"]
    )
    assert active.json() is None

    async with companion_client.session_factory() as session:
        work_session = await session.scalar(
            select(WorkSession).where(WorkSession.id == uuid.UUID(session_id))
        )
        assert work_session is not None
        assert work_session.ended_at is not None
        assert work_session.duration_seconds == pytest.approx(600, abs=5)

    restarted = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert restarted.status_code == 201
    assert restarted.json()["task_id"] == scenario["task"]["id"]

    async with companion_client.session_factory() as session:
        work_session = await session.scalar(
            select(WorkSession).where(WorkSession.id == uuid.UUID(restarted.json()["id"]))
        )
        assert work_session is not None
        work_session.started_at = datetime.now(UTC) - timedelta(minutes=20)
        work_session.last_heartbeat_at = datetime.now(UTC) - timedelta(minutes=10)
        await session.commit()

    stopped = await companion_client.post(
        f"/api/v1/companion/sessions/{restarted.json()['id']}/stop",
        headers=scenario["dev"],
    )
    assert stopped.status_code == 200
    assert stopped.json()["duration_seconds"] == pytest.approx(600, abs=5)


@pytest.mark.asyncio
async def test_screenshot_upload_storage_and_access(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    session_id = started.json()["id"]

    capture_id = str(uuid.uuid4())
    uploaded = await upload_capture(
        companion_client, scenario["dev"], session_id, capture_id=capture_id
    )
    assert uploaded.status_code == 201, uploaded.text
    screenshot = uploaded.json()
    assert screenshot["content_type"] == "image/png"
    assert screenshot["width"] == 1
    assert screenshot["height"] == 1
    assert screenshot["size_bytes"] == len(PNG_BYTES)
    assert screenshot["task_title"] == "Implementar login"
    assert screenshot["user"]["email"] == "dev@example.com"

    duplicate = await upload_capture(
        companion_client, scenario["dev"], session_id, capture_id=capture_id
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == screenshot["id"]

    async with companion_client.session_factory() as session:
        row = await session.scalar(
            select(Screenshot).where(Screenshot.id == uuid.UUID(screenshot["id"]))
        )
        assert row is not None
        from pathlib import Path

        path = (
            Path(companion_client.settings.screenshot_dir) / row.storage_key[:2] / row.storage_key
        )
        encrypted = path.read_bytes()
        assert not encrypted.startswith(PNG_BYTES[:8])
        assert PNG_BYTES not in encrypted

    content = await companion_client.get(
        f"/api/v1/screenshots/{screenshot['id']}", headers=scenario["dev"]
    )
    assert content.status_code == 200
    assert content.content == PNG_BYTES
    assert content.headers["content-type"] == "image/png"
    assert content.headers["cache-control"] == "private, no-store"

    viewer_content = await companion_client.get(
        f"/api/v1/screenshots/{screenshot['id']}", headers=scenario["viewer"]
    )
    assert viewer_content.status_code == 200

    outsider_content = await companion_client.get(
        f"/api/v1/screenshots/{screenshot['id']}", headers=scenario["outsider"]
    )
    assert outsider_content.status_code == 403

    missing_content = await companion_client.get(
        f"/api/v1/screenshots/{uuid.uuid4()}", headers=scenario["dev"]
    )
    assert missing_content.status_code == 404

    grouped = await companion_client.get(
        f"/api/v1/boards/{scenario['board']['id']}/screenshots",
        headers=scenario["viewer"],
    )
    assert grouped.status_code == 200, grouped.text
    body = grouped.json()
    assert body["board_title"] == "Produto X"
    assert body["total_screenshots"] == 1
    assert len(body["tasks"]) == 1
    assert body["tasks"][0]["task_title"] == "Implementar login"
    assert body["tasks"][0]["assignee"]["email"] == "dev@example.com"
    assert body["tasks"][0]["total_duration_seconds"] >= 0
    assert len(body["tasks"][0]["screenshots"]) == 1

    outsider_grouped = await companion_client.get(
        f"/api/v1/boards/{scenario['board']['id']}/screenshots",
        headers=scenario["outsider"],
    )
    assert outsider_grouped.status_code == 403

    missing_board = await companion_client.get(
        f"/api/v1/boards/{uuid.uuid4()}/screenshots", headers=scenario["dev"]
    )
    assert missing_board.status_code == 404

    other_user_upload = await upload_capture(companion_client, scenario["viewer"], session_id)
    assert other_user_upload.status_code == 404

    wrong_session_capture = await upload_capture(
        companion_client, scenario["dev"], str(uuid.uuid4())
    )
    assert wrong_session_capture.status_code == 404


@pytest.mark.asyncio
async def test_screenshot_validation_and_limits(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    session_id = started.json()["id"]

    invalid = await upload_capture(
        companion_client, scenario["dev"], session_id, raw=b"not-an-image"
    )
    assert invalid.status_code == 400
    assert "Formato" in invalid.json()["error"]

    future = await upload_capture(
        companion_client,
        scenario["dev"],
        session_id,
        captured_at=(datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    )
    assert future.status_code == 400

    past = await upload_capture(
        companion_client,
        scenario["dev"],
        session_id,
        captured_at=(datetime.now(UTC) - timedelta(hours=1)).isoformat(),
    )
    assert past.status_code == 400

    naive = await upload_capture(
        companion_client,
        scenario["dev"],
        session_id,
        captured_at=datetime.now().replace(tzinfo=None).isoformat(),
    )
    assert naive.status_code == 400

    too_large = PNG_BYTES + b"\0" * (64 * 1024 + 1)
    oversized = await upload_capture(companion_client, scenario["dev"], session_id, raw=too_large)
    assert oversized.status_code == 413

    # Capturas enviadas depois do stop ainda são aceitas dentro da tolerância.
    stopped = await companion_client.post(
        f"/api/v1/companion/sessions/{session_id}/stop",
        headers=scenario["dev"],
    )
    assert stopped.status_code == 200
    after_stop = await upload_capture(companion_client, scenario["dev"], session_id)
    assert after_stop.status_code == 201

    async with companion_client.session_factory() as session:
        work_session = await session.scalar(
            select(WorkSession).where(WorkSession.id == uuid.UUID(session_id))
        )
        assert work_session is not None
        work_session.ended_at = datetime.now(UTC) - timedelta(minutes=15)
        await session.commit()

    late = await upload_capture(
        companion_client,
        scenario["dev"],
        session_id,
        captured_at=(datetime.now(UTC) - timedelta(minutes=10)).isoformat(),
    )
    assert late.status_code == 400


@pytest.mark.asyncio
async def test_screenshot_storage_corruption_returns_server_error(
    companion_client: AsyncClient,
):
    scenario = await build_scenario(companion_client)
    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    uploaded = await upload_capture(companion_client, scenario["dev"], started.json()["id"])
    assert uploaded.status_code == 201

    async with companion_client.session_factory() as session:
        row = await session.scalar(
            select(Screenshot).where(Screenshot.id == uuid.UUID(uploaded.json()["id"]))
        )
        assert row is not None
        from pathlib import Path

        path = (
            Path(companion_client.settings.screenshot_dir) / row.storage_key[:2] / row.storage_key
        )
        path.write_bytes(b"corrupted")

    response = await companion_client.get(
        f"/api/v1/screenshots/{uploaded.json()['id']}", headers=scenario["dev"]
    )
    assert response.status_code == 500


async def close_session_with_duration(
    client: AsyncClient,
    headers: dict[str, str],
    task_id: str,
    seconds: int,
    *,
    ended_at: datetime | None = None,
) -> str:
    """Cria e encerra uma sessão com duração determinística."""
    started = await start_work(client, headers, task_id)
    assert started.status_code == 201, started.text
    session_id = uuid.UUID(started.json()["id"])
    end = ended_at or datetime.now(UTC)
    async with client.session_factory() as session:
        work_session = await session.get(WorkSession, session_id)
        assert work_session is not None
        work_session.started_at = end - timedelta(seconds=seconds)
        work_session.ended_at = end
        work_session.duration_seconds = seconds
        await session.commit()
    return str(session_id)


async def create_project_with_task(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    title: str,
    assignee_id: str,
) -> tuple[str, str]:
    """Cria um quadro com uma tarefa em andamento atribuída ao usuário."""
    board_response = await client.post(
        "/api/v1/boards",
        headers=headers,
        json={"title": title, "description": None},
    )
    assert board_response.status_code == 201, board_response.text
    board = board_response.json()
    column = next(item for item in board["columns"] if item["status"] == "in_progress")
    task_response = await client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column["id"], "title": f"Tarefa de {title}", "assignee_id": assignee_id},
    )
    assert task_response.status_code == 201, task_response.text
    return board["id"], task_response.json()["id"]


@pytest.mark.asyncio
async def test_user_hours_aggregate_closed_sessions_by_project(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 3600
    )
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 1800
    )

    response = await companion_client.get("/api/v1/companion/hours", headers=scenario["dev"])
    assert response.status_code == 200
    [total] = response.json()
    assert total["board_id"] == scenario["board"]["id"]
    assert total["board_title"] == "Produto X"
    assert total["total_duration_seconds"] == 5400
    assert total["sessions_count"] == 2
    assert total["last_session_at"] is not None


@pytest.mark.asyncio
async def test_user_hours_ignore_active_sessions_and_other_users(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 600
    )
    active = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert active.status_code == 201

    response = await companion_client.get("/api/v1/companion/hours", headers=scenario["dev"])
    assert response.json()[0]["total_duration_seconds"] == 600
    assert response.json()[0]["sessions_count"] == 1

    viewer_hours = await companion_client.get("/api/v1/companion/hours", headers=scenario["viewer"])
    assert viewer_hours.status_code == 200
    assert viewer_hours.json() == []


@pytest.mark.asyncio
async def test_board_hours_group_by_member_and_require_admin(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 3600
    )
    board_id = scenario["board"]["id"]

    owner_response = await companion_client.get(
        f"/api/v1/companion/boards/{board_id}/hours", headers=scenario["owner"]
    )
    assert owner_response.status_code == 200
    board_hours = owner_response.json()
    assert board_hours["board_title"] == "Produto X"
    assert board_hours["total_duration_seconds"] == 3600
    assert len(board_hours["members"]) == 1
    assert board_hours["members"][0]["user"]["email"] == "dev@example.com"
    assert board_hours["members"][0]["total_duration_seconds"] == 3600
    assert board_hours["members"][0]["sessions_count"] == 1

    for headers in (scenario["dev"], scenario["viewer"], scenario["outsider"]):
        forbidden = await companion_client.get(
            f"/api/v1/companion/boards/{board_id}/hours", headers=headers
        )
        assert forbidden.status_code == 403

    missing = await companion_client.get(
        f"/api/v1/companion/boards/{uuid.uuid4()}/hours", headers=scenario["owner"]
    )
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_hours_summary_totals_by_project(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    now = datetime.now(UTC)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 3600, ended_at=now
    )
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        scenario["task"]["id"],
        1800,
        ended_at=now - timedelta(hours=2),
    )
    board_id, task_id = await create_project_with_task(
        companion_client, scenario["dev"], title="Outro projeto", assignee_id=scenario["dev_id"]
    )
    await close_session_with_duration(
        companion_client, scenario["dev"], task_id, 900, ended_at=now - timedelta(hours=1)
    )

    response = await companion_client.get("/api/v1/companion/hours/resumo", headers=scenario["dev"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_duration_seconds"] == 6300
    assert body["sessions_count"] == 3
    assert len(body["projects"]) == 2
    totals = {project["board_id"]: project for project in body["projects"]}
    assert totals[scenario["board"]["id"]]["board_title"] == "Produto X"
    assert totals[scenario["board"]["id"]]["total_duration_seconds"] == 5400
    assert totals[scenario["board"]["id"]]["sessions_count"] == 2
    assert totals[board_id]["board_title"] == "Outro projeto"
    assert totals[board_id]["total_duration_seconds"] == 900
    assert totals[board_id]["sessions_count"] == 1


@pytest.mark.asyncio
async def test_hours_summary_filters_by_period_in_sao_paulo(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    task_id = scenario["task"]["id"]
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        task_id,
        600,
        ended_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
    )
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        task_id,
        1200,
        ended_at=datetime(2026, 1, 15, 2, 0, tzinfo=UTC),
    )
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        task_id,
        1800,
        ended_at=datetime(2026, 1, 15, 3, 0, tzinfo=UTC),
    )

    response = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"inicio": "2026-01-14T00:00:00", "fim": "2026-01-15T00:00:00"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_duration_seconds"] == 1200
    assert body["sessions_count"] == 1

    since = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"inicio": "2026-01-15T00:00:00"},
    )
    assert since.json()["total_duration_seconds"] == 1800

    until = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"fim": "2026-01-15T00:00:00"},
    )
    assert until.json()["total_duration_seconds"] == 1800


@pytest.mark.asyncio
async def test_hours_summary_filters_by_project_without_leaking(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    now = datetime.now(UTC)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 1200, ended_at=now
    )
    board_id, task_id = await create_project_with_task(
        companion_client, scenario["dev"], title="Outro projeto", assignee_id=scenario["dev_id"]
    )
    await close_session_with_duration(
        companion_client, scenario["dev"], task_id, 600, ended_at=now - timedelta(hours=1)
    )

    filtered = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"projeto": board_id},
    )
    assert filtered.status_code == 200, filtered.text
    body = filtered.json()
    assert body["total_duration_seconds"] == 600
    assert body["sessions_count"] == 1
    assert [project["board_id"] for project in body["projects"]] == [board_id]

    removed = await companion_client.delete(
        f"/api/v1/boards/{scenario['board']['id']}/members/{scenario['dev_id']}",
        headers=scenario["owner"],
    )
    assert removed.status_code == 204

    empty = {"total_duration_seconds": 0, "sessions_count": 0, "projects": []}
    hidden = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"projeto": scenario["board"]["id"]},
    )
    assert hidden.status_code == 200
    assert hidden.json() == empty

    missing = await companion_client.get(
        "/api/v1/companion/hours/resumo",
        headers=scenario["dev"],
        params={"projeto": str(uuid.uuid4())},
    )
    assert missing.status_code == 200
    assert missing.json() == empty


@pytest.mark.asyncio
async def test_hours_summary_ignores_active_sessions_and_other_users(
    companion_client: AsyncClient,
):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 600
    )
    active = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert active.status_code == 201

    owner_id = await user_id_for(companion_client, scenario["owner_email"])
    owner_task = await companion_client.post(
        "/api/v1/boards/tasks",
        headers=scenario["owner"],
        json={
            "column_id": scenario["in_progress_column"]["id"],
            "title": "Tarefa do dono",
            "assignee_id": owner_id,
        },
    )
    assert owner_task.status_code == 201
    await close_session_with_duration(
        companion_client, scenario["owner"], owner_task.json()["id"], 1200
    )

    response = await companion_client.get("/api/v1/companion/hours/resumo", headers=scenario["dev"])
    assert response.status_code == 200
    assert response.json()["total_duration_seconds"] == 600
    assert response.json()["sessions_count"] == 1

    owner_summary = await companion_client.get(
        "/api/v1/companion/hours/resumo", headers=scenario["owner"]
    )
    assert owner_summary.json()["total_duration_seconds"] == 1200
    assert owner_summary.json()["sessions_count"] == 1

    for headers in (scenario["viewer"], scenario["outsider"]):
        other = await companion_client.get("/api/v1/companion/hours/resumo", headers=headers)
        assert other.status_code == 200
        assert other.json() == {"total_duration_seconds": 0, "sessions_count": 0, "projects": []}


@pytest.mark.asyncio
async def test_sessions_history_lists_finished_sessions_newest_first(
    companion_client: AsyncClient,
):
    scenario = await build_scenario(companion_client)
    older = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
    newer = datetime(2026, 1, 10, 15, 0, tzinfo=UTC)
    await close_session_with_duration(
        companion_client, scenario["dev"], scenario["task"]["id"], 600, ended_at=older
    )
    board_id, task_id = await create_project_with_task(
        companion_client, scenario["dev"], title="Outro projeto", assignee_id=scenario["dev_id"]
    )
    await close_session_with_duration(
        companion_client, scenario["dev"], task_id, 1200, ended_at=newer
    )
    active = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    assert active.status_code == 201

    response = await companion_client.get("/api/v1/companion/sessions", headers=scenario["dev"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["has_more"] is False
    assert body["next_cursor"] is None
    items = body["items"]
    assert len(items) == 2
    assert [item["duration_seconds"] for item in items] == [1200, 600]
    newest, oldest = items
    assert newest["board_id"] == board_id
    assert newest["board_title"] == "Outro projeto"
    assert newest["task_id"] == task_id
    assert newest["task_title"] == "Tarefa de Outro projeto"
    assert datetime.fromisoformat(newest["started_at"]) == newer - timedelta(seconds=1200)
    assert datetime.fromisoformat(newest["ended_at"]) == newer
    assert oldest["board_title"] == "Produto X"
    assert oldest["task_title"] == "Implementar login"


@pytest.mark.asyncio
async def test_sessions_history_paginates_by_cursor(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    base = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
    expected = []
    for index in range(5):
        ended_at = base + timedelta(hours=index)
        await close_session_with_duration(
            companion_client,
            scenario["dev"],
            scenario["task"]["id"],
            600 + index,
            ended_at=ended_at,
        )
        expected.append(ended_at)

    first = await companion_client.get(
        "/api/v1/companion/sessions", headers=scenario["dev"], params={"limit": 2}
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["has_more"] is True
    assert body["next_cursor"] is not None
    assert [item["duration_seconds"] for item in body["items"]] == [604, 603]

    second = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"limit": 2, "cursor": body["next_cursor"]},
    )
    assert second.status_code == 200
    assert second.json()["has_more"] is True
    assert [item["duration_seconds"] for item in second.json()["items"]] == [602, 601]

    third = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"limit": 2, "cursor": second.json()["next_cursor"]},
    )
    assert third.status_code == 200
    assert third.json()["has_more"] is False
    assert third.json()["next_cursor"] is None
    assert [item["duration_seconds"] for item in third.json()["items"]] == [600]

    collected = []
    for page in (body, second.json(), third.json()):
        collected.extend(item["ended_at"] for item in page["items"])
    assert [datetime.fromisoformat(value) for value in collected] == list(reversed(expected))

    invalid = await companion_client.get(
        "/api/v1/companion/sessions", headers=scenario["dev"], params={"cursor": "not-a-cursor"}
    )
    assert invalid.status_code == 422

    for limit in (0, 101):
        out_of_range = await companion_client.get(
            "/api/v1/companion/sessions", headers=scenario["dev"], params={"limit": limit}
        )
        assert out_of_range.status_code == 422


@pytest.mark.asyncio
async def test_sessions_history_filters_by_period_project_and_user(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        scenario["task"]["id"],
        600,
        ended_at=datetime(2026, 1, 15, 2, 0, tzinfo=UTC),
    )
    board_id, task_id = await create_project_with_task(
        companion_client, scenario["dev"], title="Outro projeto", assignee_id=scenario["dev_id"]
    )
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        task_id,
        900,
        ended_at=datetime(2026, 2, 1, 2, 0, tzinfo=UTC),
    )

    owner_id = await user_id_for(companion_client, scenario["owner_email"])
    owner_task = await companion_client.post(
        "/api/v1/boards/tasks",
        headers=scenario["owner"],
        json={
            "column_id": scenario["in_progress_column"]["id"],
            "title": "Tarefa do dono",
            "assignee_id": owner_id,
        },
    )
    assert owner_task.status_code == 201
    await close_session_with_duration(
        companion_client,
        scenario["owner"],
        owner_task.json()["id"],
        300,
        ended_at=datetime(2026, 1, 15, 2, 0, tzinfo=UTC),
    )

    # 2026-02-01T02:00Z é 31/01 23:00 em São Paulo: entra na janela de janeiro local.
    january = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"inicio": "2026-01-01T00:00:00", "fim": "2026-02-01T00:00:00"},
    )
    assert january.status_code == 200, january.text
    assert [item["duration_seconds"] for item in january.json()["items"]] == [900, 600]

    first_week = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"inicio": "2026-01-01T00:00:00", "fim": "2026-01-31T00:00:00"},
    )
    assert [item["duration_seconds"] for item in first_week.json()["items"]] == [600]

    by_project = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"projeto": board_id},
    )
    assert [item["board_id"] for item in by_project.json()["items"]] == [board_id]

    removed = await companion_client.delete(
        f"/api/v1/boards/{scenario['board']['id']}/members/{scenario['dev_id']}",
        headers=scenario["owner"],
    )
    assert removed.status_code == 204

    empty_page = {"items": [], "next_cursor": None, "has_more": False}
    hidden = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"projeto": scenario["board"]["id"]},
    )
    assert hidden.status_code == 200
    assert hidden.json() == empty_page

    missing = await companion_client.get(
        "/api/v1/companion/sessions",
        headers=scenario["dev"],
        params={"projeto": str(uuid.uuid4())},
    )
    assert missing.status_code == 200
    assert missing.json() == empty_page

    viewer = await companion_client.get("/api/v1/companion/sessions", headers=scenario["viewer"])
    assert viewer.status_code == 200
    assert viewer.json() == empty_page


@pytest.mark.asyncio
async def test_manager_interpreta_limites_sem_fuso_em_sao_paulo(companion_client: AsyncClient):
    scenario = await build_scenario(companion_client)
    await close_session_with_duration(
        companion_client,
        scenario["dev"],
        scenario["task"]["id"],
        600,
        ended_at=datetime(2026, 1, 15, 2, 0, tzinfo=UTC),
    )

    async with companion_client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "dev@example.com"))
        assert user is not None

        january_14 = await companion_manager.hours_summary(
            session,
            user,
            start=datetime(2026, 1, 14, 0, 0),
            end=datetime(2026, 1, 15, 0, 0),
        )
        assert january_14.total_duration_seconds == 600

        january_15 = await companion_manager.hours_summary(
            session,
            user,
            start=datetime(2026, 1, 15, 0, 0),
            end=datetime(2026, 1, 16, 0, 0),
        )
        assert january_15.total_duration_seconds == 0

        page = await companion_manager.list_sessions(
            session,
            user,
            limit=1,
            start=datetime(2026, 1, 14, 0, 0),
            end=datetime(2026, 1, 15, 0, 0),
        )
        assert [item.duration_seconds for item in page.items] == [600]
        assert page.has_more is False
