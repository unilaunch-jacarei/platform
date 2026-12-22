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


async def make_moderator(client: AsyncClient, email: str) -> None:
    """Promove o usuário a Moderador (is_superuser) no banco de testes."""
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_superuser = True
        await session.commit()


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

    # Evidências nunca aparecem na interface comum: nem membro, nem Cliente
    # (viewer), nem o responsável pela captura; apenas o Moderador (ADR 0002, 7).
    for audience in ("dev", "owner", "viewer", "outsider"):
        denied_content = await companion_client.get(
            f"/api/v1/screenshots/{screenshot['id']}", headers=scenario[audience]
        )
        assert denied_content.status_code == 403, audience
        assert denied_content.json()["code"] == "forbidden"

    await make_moderator(companion_client, scenario["viewer_email"])
    moderator_content = await companion_client.get(
        f"/api/v1/screenshots/{screenshot['id']}", headers=scenario["viewer"]
    )
    assert moderator_content.status_code == 200
    assert moderator_content.content == PNG_BYTES
    assert moderator_content.headers["content-type"] == "image/png"
    assert moderator_content.headers["cache-control"] == "private, no-store"

    missing_content = await companion_client.get(
        f"/api/v1/screenshots/{uuid.uuid4()}", headers=scenario["viewer"]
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

    for audience in ("dev", "owner", "outsider"):
        denied_grouped = await companion_client.get(
            f"/api/v1/boards/{scenario['board']['id']}/screenshots",
            headers=scenario[audience],
        )
        assert denied_grouped.status_code == 403, audience
        assert denied_grouped.json()["code"] == "forbidden"

    missing_board = await companion_client.get(
        f"/api/v1/boards/{uuid.uuid4()}/screenshots", headers=scenario["viewer"]
    )
    assert missing_board.status_code == 404

    other_user_upload = await upload_capture(companion_client, scenario["viewer"], session_id)
    assert other_user_upload.status_code == 404

    wrong_session_capture = await upload_capture(
        companion_client, scenario["dev"], str(uuid.uuid4())
    )
    assert wrong_session_capture.status_code == 404


@pytest.mark.asyncio
async def test_screenshots_is_moderator_only_and_does_not_leak_membership(
    companion_client: AsyncClient,
):
    scenario = await build_scenario(companion_client)
    started = await start_work(companion_client, scenario["dev"], scenario["task"]["id"])
    uploaded = await upload_capture(companion_client, scenario["dev"], started.json()["id"])
    assert uploaded.status_code == 201

    # Quem não é Moderador não distingue quadro existente de inexistente:
    # o gate de papel vem antes de qualquer consulta ao quadro.
    existing = await companion_client.get(
        f"/api/v1/boards/{scenario['board']['id']}/screenshots",
        headers=scenario["outsider"],
    )
    unknown = await companion_client.get(
        f"/api/v1/boards/{uuid.uuid4()}/screenshots", headers=scenario["outsider"]
    )
    assert existing.status_code == 403
    assert unknown.status_code == 403
    assert existing.json() == unknown.json()

    # A Auditoria do Moderador lê o conteúdo original e os metadados agrupados.
    await make_moderator(companion_client, scenario["outsider_email"])
    moderator_content = await companion_client.get(
        f"/api/v1/screenshots/{uploaded.json()['id']}", headers=scenario["outsider"]
    )
    assert moderator_content.status_code == 200
    assert moderator_content.content == PNG_BYTES

    moderator_grouped = await companion_client.get(
        f"/api/v1/boards/{scenario['board']['id']}/screenshots",
        headers=scenario["outsider"],
    )
    assert moderator_grouped.status_code == 200
    assert moderator_grouped.json()["total_screenshots"] == 1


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

    await make_moderator(companion_client, scenario["viewer_email"])
    response = await companion_client.get(
        f"/api/v1/screenshots/{uploaded.json()['id']}", headers=scenario["viewer"]
    )
    assert response.status_code == 500
