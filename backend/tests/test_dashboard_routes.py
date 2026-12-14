import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.badges.models import Badge, BadgeGrantType, UserBadge
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    Task,
    TaskAuditLog,
    TaskPriority,
)
from backend.domains.companion.models import WorkSession
from backend.domains.social.models import Post, PostAuthorType, PostType, PostVisibility
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def dashboard_client():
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


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register(client: AsyncClient, email: str, *, superuser: bool = False) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    if superuser:
        async with client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == email))
            user.is_superuser = True
            await session.commit()
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


async def user_id_for(client: AsyncClient, email: str) -> uuid.UUID:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.id


@pytest.mark.asyncio
async def test_dashboard_requires_session(dashboard_client: AsyncClient):
    response = await dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_dashboard_rejects_out_of_range_limits(dashboard_client: AsyncClient):
    token = await register(dashboard_client, "limites@example.com")

    for query in (
        "recent_limit=0",
        "recent_limit=51",
        "recent_limit=abc",
        "badges_limit=0",
        "badges_limit=21",
        "badges_limit=abc",
    ):
        response = await dashboard_client.get(f"/api/v1/dashboard?{query}", headers=auth(token))
        assert response.status_code == 422, query

    for query in ("recent_limit=1", "recent_limit=50", "badges_limit=1", "badges_limit=20"):
        response = await dashboard_client.get(f"/api/v1/dashboard?{query}", headers=auth(token))
        assert response.status_code == 200, query


@pytest.mark.asyncio
async def test_dashboard_applies_recent_and_badge_limits(dashboard_client: AsyncClient):
    token = await register(dashboard_client, "truncado@example.com")
    user_id = await user_id_for(dashboard_client, "truncado@example.com")
    now = datetime.now(UTC)

    async with dashboard_client.session_factory() as session:
        for index in range(3):
            badge = Badge(name=f"Conquista {index}", grant_type=BadgeGrantType.MERIT)
            session.add(badge)
            await session.flush()
            session.add(
                UserBadge(
                    user_id=user_id,
                    badge_id=badge.id,
                    awarded_at=now - timedelta(hours=index),
                )
            )
        session.add_all(
            [
                Post(
                    user_id=user_id,
                    author_type=PostAuthorType.USER,
                    post_type=PostType.STATUS,
                    content=f"Publicação {index}",
                    visibility=PostVisibility.PUBLIC,
                    created_at=now - timedelta(hours=index),
                )
                for index in range(3)
            ]
        )
        await session.commit()

    response = await dashboard_client.get(
        "/api/v1/dashboard?recent_limit=2&badges_limit=1", headers=auth(token)
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["recent_activity"]) == 2
    assert len(body["recent_badges"]) == 1
    assert body["recent_badges"][0]["name"] == "Conquista 0"


@pytest.mark.asyncio
async def test_dashboard_isolates_two_users(dashboard_client: AsyncClient):
    token_a = await register(dashboard_client, "ana@example.com")
    token_b = await register(dashboard_client, "bruno@example.com")
    ana_id = await user_id_for(dashboard_client, "ana@example.com")
    bruno_id = await user_id_for(dashboard_client, "bruno@example.com")
    now = datetime.now(UTC)

    async with dashboard_client.session_factory() as session:
        ana_board = Board(title="Projeto Alfa", owner_id=ana_id)
        bruno_board = Board(title="Projeto Beta", owner_id=bruno_id)
        session.add_all([ana_board, bruno_board])
        await session.flush()
        ana_done = BoardColumn(
            board_id=ana_board.id, name="Concluído", status=BoardColumnStatus.DONE, position=0
        )
        bruno_done = BoardColumn(
            board_id=bruno_board.id, name="Concluído", status=BoardColumnStatus.DONE, position=0
        )
        session.add_all([ana_done, bruno_done])
        await session.flush()
        ana_task = Task(
            column_id=ana_done.id,
            title="Tarefa da Ana",
            assignee_id=ana_id,
            priority=TaskPriority.MEDIUM,
            position=0,
            completed_at=now,
        )
        bruno_task = Task(
            column_id=bruno_done.id,
            title="Tarefa do Bruno",
            assignee_id=bruno_id,
            priority=TaskPriority.MEDIUM,
            position=0,
            completed_at=now,
        )
        ana_badge = Badge(name="Conquista da Ana", grant_type=BadgeGrantType.MERIT)
        bruno_badge = Badge(name="Conquista do Bruno", grant_type=BadgeGrantType.MERIT)
        session.add_all([ana_task, bruno_task, ana_badge, bruno_badge])
        await session.flush()
        session.add_all(
            [
                UserBadge(user_id=ana_id, badge_id=ana_badge.id, awarded_at=now),
                UserBadge(user_id=bruno_id, badge_id=bruno_badge.id, awarded_at=now),
                WorkSession(
                    board_id=ana_board.id,
                    user_id=ana_id,
                    started_at=now - timedelta(hours=1),
                    last_heartbeat_at=now,
                    ended_at=now,
                    duration_seconds=1111,
                ),
                WorkSession(
                    board_id=bruno_board.id,
                    user_id=bruno_id,
                    started_at=now - timedelta(hours=2),
                    last_heartbeat_at=now,
                    ended_at=now,
                    duration_seconds=2222,
                ),
                TaskAuditLog(
                    task_id=ana_task.id,
                    task_title="Tarefa da Ana",
                    user_id=ana_id,
                    action="UPDATED",
                    created_at=now,
                ),
                TaskAuditLog(
                    task_id=bruno_task.id,
                    task_title="Tarefa do Bruno",
                    user_id=bruno_id,
                    action="UPDATED",
                    created_at=now,
                ),
            ]
        )
        await session.commit()

    response_a = await dashboard_client.get("/api/v1/dashboard", headers=auth(token_a))
    response_b = await dashboard_client.get("/api/v1/dashboard", headers=auth(token_b))

    assert response_a.status_code == 200, response_a.text
    assert response_b.status_code == 200, response_b.text
    body_a = response_a.json()
    body_b = response_b.json()

    assert body_a["summary"]["hours_total_seconds"] == 1111
    assert body_a["summary"]["badges_earned"] == 1
    assert body_a["summary"]["completed_tasks"] == 1
    assert [badge["name"] for badge in body_a["recent_badges"]] == ["Conquista da Ana"]
    assert "Tarefa da Ana" in body_a["recent_activity"][0]["description"]
    assert "Bruno" not in response_a.text

    assert body_b["summary"]["hours_total_seconds"] == 2222
    assert body_b["summary"]["badges_earned"] == 1
    assert [badge["name"] for badge in body_b["recent_badges"]] == ["Conquista do Bruno"]
    assert "Tarefa do Bruno" in body_b["recent_activity"][0]["description"]
    assert "Ana" not in response_b.text


@pytest.mark.asyncio
async def test_dashboard_returns_complete_envelope(dashboard_client: AsyncClient):
    token = await register(dashboard_client, "membro@example.com")
    user_id = await user_id_for(dashboard_client, "membro@example.com")
    now = datetime.now(UTC)

    async with dashboard_client.session_factory() as session:
        board = Board(title="Projeto Visível", owner_id=user_id)
        session.add(board)
        await session.flush()
        backlog = BoardColumn(
            board_id=board.id, name="A Fazer", status=BoardColumnStatus.BACKLOG, position=0
        )
        done = BoardColumn(
            board_id=board.id, name="Concluído", status=BoardColumnStatus.DONE, position=1
        )
        session.add_all([backlog, done])
        await session.flush()
        task = Task(
            column_id=done.id,
            title="Entregar relatório",
            assignee_id=user_id,
            priority=TaskPriority.MEDIUM,
            position=0,
            completed_at=now,
        )
        session.add_all(
            [
                task,
                Task(
                    column_id=backlog.id,
                    title="Planejar sprint",
                    assignee_id=user_id,
                    priority=TaskPriority.LOW,
                    position=1,
                ),
            ]
        )
        badge = Badge(name="Fundador", grant_type=BadgeGrantType.MERIT)
        session.add(badge)
        await session.flush()
        session.add_all(
            [
                UserBadge(user_id=user_id, badge_id=badge.id, awarded_at=now - timedelta(hours=2)),
                WorkSession(
                    board_id=board.id,
                    user_id=user_id,
                    started_at=now - timedelta(hours=1),
                    last_heartbeat_at=now,
                    ended_at=now,
                    duration_seconds=3600,
                ),
                Post(
                    user_id=user_id,
                    author_type=PostAuthorType.USER,
                    post_type=PostType.STATUS,
                    content="Comecei a sprint",
                    visibility=PostVisibility.PUBLIC,
                    created_at=now - timedelta(hours=1),
                ),
                TaskAuditLog(
                    task_id=task.id,
                    task_title="Entregar relatório",
                    user_id=user_id,
                    action="UPDATED",
                    changes="Alterado priority de 'medium' para 'high'",
                    created_at=now - timedelta(hours=3),
                ),
            ]
        )
        await session.commit()

    response = await dashboard_client.get("/api/v1/dashboard", headers=auth(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"summary", "weekly_activity", "recent_activity", "recent_badges"}
    assert body["summary"] == {
        "hours_total_seconds": 3600,
        "hours_week_seconds": 3600,
        "active_projects": 1,
        "completed_projects": 0,
        "completed_tasks": 1,
        "completed_tasks_week": 1,
        "badges_earned": 1,
        "badges_month": 1,
        "average_progress_percent": 50,
    }
    assert len(body["weekly_activity"]) == 7
    assert sum(point["duration_seconds"] for point in body["weekly_activity"]) == 3600
    assert [item["kind"] for item in body["recent_activity"]] == [
        "publication",
        "badge",
        "task",
    ]
    assert body["recent_activity"][2]["description"] == ("Atualizou a tarefa “Entregar relatório”.")
    assert body["recent_activity"][2]["board_id"] == str(board.id)
    assert body["recent_badges"] == [
        {
            "badge_id": str(badge.id),
            "name": "Fundador",
            "icon": None,
            "image_url": None,
            "tier": "common",
            "board_id": None,
            "awarded_at": (now - timedelta(hours=2)).isoformat().replace("+00:00", "Z"),
        }
    ]


@pytest.mark.asyncio
async def test_dashboard_superuser_aggregates_foreign_boards(dashboard_client: AsyncClient):
    owner_token = await register(dashboard_client, "dono@example.com")
    moderator_token = await register(dashboard_client, "moderador@example.com", superuser=True)
    owner_id = await user_id_for(dashboard_client, "dono@example.com")
    now = datetime.now(UTC)

    async with dashboard_client.session_factory() as session:
        board = Board(title="Projeto do dono", owner_id=owner_id)
        session.add(board)
        await session.flush()
        done = BoardColumn(
            board_id=board.id, name="Concluído", status=BoardColumnStatus.DONE, position=0
        )
        session.add(done)
        await session.flush()
        session.add(
            Task(
                column_id=done.id,
                title="Entregue pelo dono",
                assignee_id=owner_id,
                priority=TaskPriority.MEDIUM,
                position=0,
                completed_at=now,
            )
        )
        await session.commit()

    owner_response = await dashboard_client.get("/api/v1/dashboard", headers=auth(owner_token))
    moderator_response = await dashboard_client.get(
        "/api/v1/dashboard", headers=auth(moderator_token)
    )

    assert owner_response.status_code == 200, owner_response.text
    assert moderator_response.status_code == 200, moderator_response.text
    assert owner_response.json()["summary"]["completed_projects"] == 1
    assert moderator_response.json()["summary"]["completed_projects"] == 1
    assert moderator_response.json()["summary"]["active_projects"] == 0
    assert moderator_response.json()["summary"]["average_progress_percent"] == 0


@pytest.mark.asyncio
async def test_dashboard_new_user_has_zeroed_summary_and_seven_week_days(
    dashboard_client: AsyncClient,
):
    token = await register(dashboard_client, "novato@example.com")

    response = await dashboard_client.get("/api/v1/dashboard", headers=auth(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"] == {
        "hours_total_seconds": 0,
        "hours_week_seconds": 0,
        "active_projects": 0,
        "completed_projects": 0,
        "completed_tasks": 0,
        "completed_tasks_week": 0,
        "badges_earned": 0,
        "badges_month": 0,
        "average_progress_percent": 0,
    }
    assert len(body["weekly_activity"]) == 7
    assert [point["duration_seconds"] for point in body["weekly_activity"]] == [0] * 7
    dates = [point["date"] for point in body["weekly_activity"]]
    assert dates == sorted(dates)
    assert body["recent_activity"] == []
    assert body["recent_badges"] == []
