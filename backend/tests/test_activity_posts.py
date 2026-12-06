import uuid

import pytest
import pytest_asyncio
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import backend.domains.boards.models  # noqa: F401 — registra Board nas FKs
from backend.database import Base
from backend.domains.boards.manager import board_manager
from backend.domains.boards.models import BoardColumnStatus, Task
from backend.domains.boards.schemas import BoardCreate, TaskUpdate
from backend.domains.social.models import Post, PostEventType, PostType
from backend.domains.social.service import create_activity_post
from backend.domains.usuarios.models import User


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
            post_type=PostType.TASK,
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
            post_type=PostType.TASK,
            event_type=PostEventType.TASK,
            event_id=event_id,
            user_id=user.id,
            content="Concluiu a tarefa “X”.",
        )
        second = await create_activity_post(
            activity_session,
            post_type=PostType.TASK,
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
