import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.badges.models import Badge, BadgeGrantType, UserBadge
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
    BoardRole,
    Task,
    TaskAuditLog,
    TaskPriority,
)
from backend.domains.companion.models import WorkSession
from backend.domains.dashboard.manager import dashboard_manager
from backend.domains.social.models import Post, PostAuthorType, PostType
from backend.domains.usuarios.models import User

NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC)


@pytest_asyncio.fixture
async def dashboard_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def dashboard_user(dashboard_session: AsyncSession) -> User:
    user = User(
        email="dashboard_user@example.com",
        hashed_password="hashed_dummy_password",
        nome="Dashboard User",
        is_active=True,
        is_superuser=False,
    )
    dashboard_session.add(user)
    await dashboard_session.commit()
    await dashboard_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def seeded_dashboard(dashboard_session: AsyncSession, dashboard_user: User):
    other = User(
        email="other@example.com",
        hashed_password="hashed_dummy_password",
        nome="Outra Pessoa",
        is_active=True,
        is_superuser=False,
    )
    dashboard_session.add(other)
    await dashboard_session.flush()

    active_board = Board(id=uuid.uuid4(), title="Projeto Ativo", owner_id=dashboard_user.id)
    completed_board = Board(id=uuid.uuid4(), title="Projeto Concluído", owner_id=other.id)
    foreign_board = Board(id=uuid.uuid4(), title="Projeto Alheio", owner_id=other.id)
    dashboard_session.add_all([active_board, completed_board, foreign_board])
    await dashboard_session.flush()

    dashboard_session.add(
        BoardMember(
            board_id=completed_board.id,
            user_id=dashboard_user.id,
            role=BoardRole.MEMBER,
        )
    )

    def column(board: Board, name: str, status: BoardColumnStatus, position: int):
        return BoardColumn(
            board_id=board.id,
            name=name,
            status=status,
            position=position,
        )

    active_backlog = column(active_board, "A Fazer", BoardColumnStatus.BACKLOG, 0)
    active_done = column(active_board, "Concluído", BoardColumnStatus.DONE, 1)
    completed_done = column(completed_board, "Concluído", BoardColumnStatus.DONE, 0)
    foreign_done = column(foreign_board, "Concluído", BoardColumnStatus.DONE, 0)
    dashboard_session.add_all([active_backlog, active_done, completed_done, foreign_done])
    await dashboard_session.flush()

    def task(column: BoardColumn, title: str, assignee: User, completed_at=None):
        return Task(
            column_id=column.id,
            title=title,
            assignee_id=assignee.id,
            priority=TaskPriority.MEDIUM,
            position=0,
            completed_at=completed_at,
        )

    dashboard_session.add_all(
        [
            task(active_backlog, "Pendente", dashboard_user),
            task(active_done, "Entregue nesta semana", dashboard_user, NOW - timedelta(days=1)),
            task(
                completed_done, "Entregue no mês passado", dashboard_user, NOW - timedelta(days=20)
            ),
            task(foreign_done, "Alheia", other, NOW - timedelta(days=1)),
        ]
    )

    dashboard_session.add_all(
        [
            WorkSession(
                board_id=active_board.id,
                user_id=dashboard_user.id,
                started_at=NOW - timedelta(hours=2),
                last_heartbeat_at=NOW - timedelta(hours=1),
                ended_at=NOW - timedelta(hours=1),
                duration_seconds=3600,
            ),
            WorkSession(
                board_id=active_board.id,
                user_id=dashboard_user.id,
                started_at=NOW - timedelta(days=20),
                last_heartbeat_at=NOW - timedelta(days=20),
                ended_at=NOW - timedelta(days=20),
                duration_seconds=1800,
            ),
            WorkSession(
                board_id=active_board.id,
                user_id=dashboard_user.id,
                started_at=NOW - timedelta(minutes=30),
                last_heartbeat_at=NOW,
                ended_at=None,
                duration_seconds=9999,
            ),
        ]
    )

    earned = Badge(name="Fundador", grant_type=BadgeGrantType.MERIT)
    old = Badge(name="Colaborador", grant_type=BadgeGrantType.MERIT)
    dashboard_session.add_all([earned, old])
    await dashboard_session.flush()
    dashboard_session.add_all(
        [
            UserBadge(
                user_id=dashboard_user.id,
                badge_id=earned.id,
                awarded_at=NOW - timedelta(days=2),
            ),
            UserBadge(
                user_id=dashboard_user.id,
                badge_id=old.id,
                awarded_at=NOW - timedelta(days=40),
            ),
        ]
    )

    await dashboard_session.commit()
    return dashboard_user


@pytest.mark.asyncio
async def test_summary_counts_only_member_projects_and_current_periods(
    dashboard_session: AsyncSession, seeded_dashboard: User
):
    summary = await dashboard_manager.summary(dashboard_session, seeded_dashboard.id, now=NOW)

    assert summary.hours_total_seconds == 5400
    assert summary.hours_week_seconds == 3600
    assert summary.active_projects == 1
    assert summary.completed_projects == 1
    assert summary.completed_tasks == 2
    assert summary.completed_tasks_week == 1
    assert summary.badges_earned == 2
    assert summary.badges_month == 1
    assert summary.average_progress_percent == 75


@pytest.mark.asyncio
async def test_weekly_activity_buckets_by_sao_paulo_day(
    dashboard_session: AsyncSession, seeded_dashboard: User
):
    board_id = await dashboard_session.scalar(select(Board.id))
    dashboard_session.add(
        WorkSession(
            board_id=board_id,
            user_id=seeded_dashboard.id,
            started_at=datetime(2026, 12, 9, 2, 0, tzinfo=UTC),
            last_heartbeat_at=datetime(2026, 12, 9, 3, 30, tzinfo=UTC),
            ended_at=datetime(2026, 12, 9, 3, 30, tzinfo=UTC),
            duration_seconds=1800,
        )
    )
    await dashboard_session.commit()

    points = await dashboard_manager.weekly_activity(
        dashboard_session, seeded_dashboard.id, now=NOW
    )

    assert [point.date for point in points] == [
        date(2026, 12, 7),
        date(2026, 12, 8),
        date(2026, 12, 9),
        date(2026, 12, 10),
        date(2026, 12, 11),
        date(2026, 12, 12),
        date(2026, 12, 13),
    ]
    assert [point.duration_seconds for point in points] == [0, 0, 5400, 0, 0, 0, 0]


@pytest.mark.asyncio
async def test_recent_badges_returns_most_recent_first(
    dashboard_session: AsyncSession, seeded_dashboard: User
):
    badges = await dashboard_manager.recent_badges(dashboard_session, seeded_dashboard.id, limit=1)

    assert len(badges) == 1
    assert badges[0].name == "Fundador"
    assert badges[0].tier == "common"
    assert badges[0].awarded_at == NOW - timedelta(days=2)


@pytest.mark.asyncio
async def test_summary_is_zeroed_for_user_without_activity(
    dashboard_session: AsyncSession, dashboard_user: User
):
    summary = await dashboard_manager.summary(dashboard_session, dashboard_user.id, now=NOW)

    assert summary.model_dump() == {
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


@pytest.mark.asyncio
async def test_recent_activity_merges_tasks_badges_and_own_posts(
    dashboard_session: AsyncSession, seeded_dashboard: User
):
    board_id = await dashboard_session.scalar(select(Board.id))
    dashboard_session.add_all(
        [
            TaskAuditLog(
                task_id=None,
                task_title="Tarefa antiga",
                user_id=seeded_dashboard.id,
                action="UPDATED",
                changes="Moveu a tarefa para Concluído",
                created_at=NOW - timedelta(hours=3),
            ),
            Post(
                user_id=seeded_dashboard.id,
                author_type=PostAuthorType.USER,
                post_type=PostType.STATUS,
                content="Escrevi no feed",
                project_id=board_id,
                created_at=NOW - timedelta(hours=1),
            ),
        ]
    )
    await dashboard_session.commit()

    items = await dashboard_manager.recent_activity(
        dashboard_session, seeded_dashboard.id, limit=10
    )

    assert [item.kind for item in items] == ["post", "task", "badge", "badge"]
    assert items[0].description == "Escrevi no feed"
    assert items[0].board_id == board_id
    assert items[1].description == "Moveu a tarefa para Concluído"
    assert items[2].description == "Conquistou a badge “Fundador”."
    assert items[3].description == "Conquistou a badge “Colaborador”."
