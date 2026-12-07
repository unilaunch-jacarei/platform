import base64
import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.badges.manager import badge_manager
from backend.domains.badges.models import Badge, BadgeGrantType
from backend.domains.badges.schemas import AwardBadgeRequest
from backend.domains.badges.signing import BadgeSigner
from backend.domains.boards.manager import board_manager
from backend.domains.boards.models import BoardColumnStatus, Task
from backend.domains.boards.schemas import BoardCreate, TaskUpdate
from backend.domains.companion.manager import companion_manager
from backend.domains.social.models import Post, PostEventType
from backend.domains.social.service import create_activity_post
from backend.domains.usuarios.models import User
from backend.error import ConflictError


@pytest_asyncio.fixture
async def activity_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


async def _user(session: AsyncSession, email: str = "autor@example.com") -> User:
    user = User(email=email, hashed_password="hash", nome="Autor")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


class TestCreateActivityPost:
    async def test_cria_publicacao_de_sistema(self, activity_session) -> None:
        user = await _user(activity_session)
        event_id = uuid.uuid4()

        post = await create_activity_post(
            activity_session,
            event_type=PostEventType.TASK,
            event_id=event_id,
            user_id=user.id,
            content="Concluiu a tarefa “X”.",
        )
        await activity_session.commit()

        assert post is not None
        assert post.author_type == "system"
        assert post.post_type == "task"
        assert post.event_type == "task"
        assert post.event_id == event_id
        assert post.project_id is None

    async def test_repetir_o_evento_nao_duplica(self, activity_session) -> None:
        user = await _user(activity_session)
        event_id = uuid.uuid4()

        first = await create_activity_post(
            activity_session,
            event_type=PostEventType.TASK,
            event_id=event_id,
            user_id=user.id,
            content="Concluiu a tarefa “X”.",
        )
        second = await create_activity_post(
            activity_session,
            event_type=PostEventType.TASK,
            event_id=event_id,
            user_id=user.id,
            content="Concluiu a tarefa “X”.",
        )
        await activity_session.commit()

        assert first is not None
        assert second is None
        total = await activity_session.scalar(select(func.count()).select_from(Post))
        assert total == 1

    async def test_banco_rejeita_evento_duplicado(self, activity_session) -> None:
        user = await _user(activity_session)
        event_id = uuid.uuid4()

        activity_session.add(
            Post(
                user_id=user.id,
                author_type="system",
                post_type="badge",
                content="primeira",
                event_type=PostEventType.BADGE,
                event_id=event_id,
            )
        )
        await activity_session.commit()

        activity_session.add(
            Post(
                user_id=user.id,
                author_type="system",
                post_type="badge",
                content="segunda",
                event_type=PostEventType.BADGE,
                event_id=event_id,
            )
        )
        with pytest.raises(IntegrityError):
            await activity_session.commit()
        await activity_session.rollback()

    async def test_publicacoes_manuais_nao_colidem(self, activity_session) -> None:
        user = await _user(activity_session)
        activity_session.add_all(
            [
                Post(user_id=user.id, author_type="user", post_type="status", content="a"),
                Post(user_id=user.id, author_type="user", post_type="status", content="b"),
            ]
        )
        await activity_session.commit()

        total = await activity_session.scalar(select(func.count()).select_from(Post))
        assert total == 2


async def _board_with_task(session: AsyncSession, user: User, title: str = "Configurar deploy"):
    board = await board_manager.create(session, BoardCreate(title="Projeto"), owner_id=user.id)
    backlog = next(column for column in board.columns if column.status == BoardColumnStatus.BACKLOG)
    in_progress = next(
        column for column in board.columns if column.status == BoardColumnStatus.IN_PROGRESS
    )
    done = next(column for column in board.columns if column.status == BoardColumnStatus.DONE)
    task = Task(column_id=backlog.id, title=title, description=None, position=0)
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return board, backlog, in_progress, done, task


class TestTaskCompletion:
    async def test_concluir_tarefa_gera_publicacao(self, activity_session) -> None:
        user = await _user(activity_session)
        board, _, _, done, task = await _board_with_task(activity_session, user)

        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=done.id), user_id=user.id
        )

        post = await activity_session.scalar(
            select(Post).where(Post.event_type == "task", Post.event_id == task.id)
        )
        assert post is not None
        assert post.author_type == "system"
        assert post.post_type == "task"
        assert post.project_id == board.id
        assert post.user_id == user.id
        assert "Configurar deploy" in post.content

    async def test_mover_para_coluna_intermediaria_nao_gera(self, activity_session) -> None:
        user = await _user(activity_session)
        _, _, in_progress, _, task = await _board_with_task(activity_session, user)

        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=in_progress.id), user_id=user.id
        )

        total = await activity_session.scalar(
            select(func.count()).select_from(Post).where(Post.event_type == "task")
        )
        assert total == 0

    async def test_reconcluir_nao_duplica(self, activity_session) -> None:
        user = await _user(activity_session)
        _, backlog, _, done, task = await _board_with_task(activity_session, user)

        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=done.id), user_id=user.id
        )
        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=backlog.id), user_id=user.id
        )
        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=done.id), user_id=user.id
        )

        total = await activity_session.scalar(
            select(func.count()).select_from(Post).where(Post.event_type == "task")
        )
        assert total == 1


def _signer() -> BadgeSigner:
    return BadgeSigner(base64.b64encode(b"x" * 32).decode())


class TestBadgeAward:
    async def test_conceder_badge_global_gera_publicacao(self, activity_session) -> None:
        user = await _user(activity_session)
        moderator = await _user(activity_session, "moderador@example.com")
        badge = Badge(name="Mentor", grant_type=BadgeGrantType.MERIT)
        activity_session.add(badge)
        await activity_session.commit()
        await activity_session.refresh(badge)

        award = await badge_manager.award(
            activity_session,
            badge.id,
            AwardBadgeRequest(user_id=user.id, justification="Ajudou a equipe"),
            moderator,
            _signer(),
        )

        post = await activity_session.scalar(
            select(Post).where(Post.event_type == "badge", Post.event_id == award.id)
        )
        assert post is not None
        assert post.author_type == "system"
        assert post.post_type == "badge"
        assert post.user_id == user.id
        assert post.project_id is None
        assert "Mentor" in post.content

    async def test_conceder_badge_de_projeto_gera_publicacao_restrita(
        self, activity_session
    ) -> None:
        user = await _user(activity_session)
        moderator = await _user(activity_session, "moderador@example.com")
        board = await board_manager.create(
            activity_session, BoardCreate(title="Projeto"), owner_id=moderator.id
        )
        badge = Badge(name="Destaque", grant_type=BadgeGrantType.MERIT, board_id=board.id)
        activity_session.add(badge)
        await activity_session.commit()
        await activity_session.refresh(badge)

        award = await badge_manager.award(
            activity_session,
            badge.id,
            AwardBadgeRequest(user_id=user.id, justification="Destaque no projeto"),
            moderator,
            _signer(),
        )

        post = await activity_session.scalar(
            select(Post).where(Post.event_type == "badge", Post.event_id == award.id)
        )
        assert post is not None
        assert post.project_id == board.id

    async def test_concessao_duplicada_nao_gera_segundo_post(self, activity_session) -> None:
        user = await _user(activity_session)
        moderator = await _user(activity_session, "moderador@example.com")
        badge = Badge(name="Mentor", grant_type=BadgeGrantType.MERIT)
        activity_session.add(badge)
        await activity_session.commit()
        await activity_session.refresh(badge)

        await badge_manager.award(
            activity_session,
            badge.id,
            AwardBadgeRequest(user_id=user.id, justification="Ajudou a equipe"),
            moderator,
            _signer(),
        )
        with pytest.raises(ConflictError):
            await badge_manager.award(
                activity_session,
                badge.id,
                AwardBadgeRequest(user_id=user.id, justification="Ajudou a equipe"),
                moderator,
                _signer(),
            )

        total = await activity_session.scalar(
            select(func.count()).select_from(Post).where(Post.event_type == "badge")
        )
        assert total == 1


def _auto_badge(board_id: uuid.UUID | None = None) -> Badge:
    return Badge(
        name="Primeira Hora",
        grant_type=BadgeGrantType.AUTOMATIC,
        criteria_type="hours_worked",
        criteria_value=1,
        board_id=board_id,
    )


class TestAutomaticBadgePost:
    async def test_overview_publica_badge_automatica_global(self, activity_session, monkeypatch):
        user = await _user(activity_session)
        badge = _auto_badge()
        activity_session.add(badge)
        await activity_session.commit()

        async def user_hours(_session, _user):
            return [SimpleNamespace(board_id=uuid.uuid4(), total_duration_seconds=3600)]

        monkeypatch.setattr(companion_manager, "user_hours", user_hours)

        overview = await badge_manager.overview(activity_session, user, _signer())

        assert len(overview.newly_earned) == 1
        award_id = overview.newly_earned[0].award_id
        post = await activity_session.scalar(
            select(Post).where(Post.event_type == "badge", Post.event_id == award_id)
        )
        assert post is not None
        assert post.author_type == "system"
        assert post.user_id == user.id
        assert post.project_id is None
        assert "Primeira Hora" in post.content

        again = await badge_manager.overview(activity_session, user, _signer())
        assert again.newly_earned == []
        total = await activity_session.scalar(
            select(func.count()).select_from(Post).where(Post.event_type == "badge")
        )
        assert total == 1

    async def test_overview_publica_badge_automatica_de_projeto(
        self, activity_session, monkeypatch
    ):
        user = await _user(activity_session)
        board = await board_manager.create(
            activity_session, BoardCreate(title="Projeto"), owner_id=user.id
        )
        badge = _auto_badge(board.id)
        activity_session.add(badge)
        await activity_session.commit()

        async def user_hours(_session, _user):
            return [SimpleNamespace(board_id=board.id, total_duration_seconds=3600)]

        monkeypatch.setattr(companion_manager, "user_hours", user_hours)

        overview = await badge_manager.overview(activity_session, user, _signer())

        assert len(overview.newly_earned) == 1
        award_id = overview.newly_earned[0].award_id
        post = await activity_session.scalar(
            select(Post).where(Post.event_type == "badge", Post.event_id == award_id)
        )
        assert post is not None
        assert post.project_id == board.id


class TestTaskPersistence:
    async def test_publicacao_persistida_em_outra_sessao(self, activity_session):
        user = await _user(activity_session)
        _, _, _, done, task = await _board_with_task(activity_session, user)

        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=done.id), user_id=user.id
        )

        factory = async_sessionmaker(
            activity_session.bind, class_=AsyncSession, expire_on_commit=False
        )
        async with factory() as other:
            post = await other.scalar(
                select(Post).where(Post.event_type == "task", Post.event_id == task.id)
            )
            assert post is not None

    async def test_conclusao_com_evento_existente_nao_falha(self, activity_session):
        user = await _user(activity_session)
        _, _, _, done, task = await _board_with_task(activity_session, user)
        activity_session.add(
            Post(
                user_id=user.id,
                author_type="system",
                post_type="task",
                content="já publicado",
                event_type=PostEventType.TASK,
                event_id=task.id,
            )
        )
        await activity_session.commit()

        await board_manager.update_task(
            activity_session, task.id, TaskUpdate(column_id=done.id), user_id=user.id
        )

        assert task.column_id == done.id
        total = await activity_session.scalar(
            select(func.count()).select_from(Post).where(Post.event_id == task.id)
        )
        assert total == 1

    async def test_evento_duplicado_nao_derruba_a_transacao(self, activity_session, monkeypatch):
        user = await _user(activity_session)
        event_id = uuid.uuid4()
        activity_session.add(
            Post(
                user_id=user.id,
                author_type="system",
                post_type="task",
                content="original",
                event_type=PostEventType.TASK,
                event_id=event_id,
            )
        )
        await activity_session.commit()

        original_scalar = activity_session.scalar
        calls = 0

        async def fake_scalar(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return None
            return await original_scalar(*args, **kwargs)

        monkeypatch.setattr(activity_session, "scalar", fake_scalar)

        result = await create_activity_post(
            activity_session,
            event_type=PostEventType.TASK,
            event_id=event_id,
            user_id=user.id,
            content="rival",
        )

        assert result is None
        total = await activity_session.scalar(select(func.count()).select_from(Post))
        assert total == 1
