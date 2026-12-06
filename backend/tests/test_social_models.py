import uuid

import pytest
import pytest_asyncio
from sqlalchemy import CheckConstraint, UniqueConstraint, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import configure_mappers

import backend.domains.boards.models  # noqa: F401 — registra Board nas FKs
from backend.database import Base
from backend.domains.social.models import (
    Comment,
    CommentLike,
    Post,
    PostAuthorType,
    PostBookmark,
    PostEventType,
    PostLike,
    PostType,
)
from backend.domains.usuarios.models import User

SOCIAL_TABLES = {"posts", "comments", "post_likes", "post_bookmarks", "comment_likes"}


def _check_names(table_name: str) -> set[str]:
    table = Base.metadata.tables[table_name]
    return {c.name for c in table.constraints if isinstance(c, CheckConstraint)}


def _unique_by_name(table_name: str) -> dict[str, set[str]]:
    table = Base.metadata.tables[table_name]
    return {
        c.name: {column.name for column in c.columns}
        for c in table.constraints
        if isinstance(c, UniqueConstraint) and c.name
    }


def _foreign_key(table_name: str, column_name: str):
    return next(iter(Base.metadata.tables[table_name].columns[column_name].foreign_keys))


class TestSchema:
    """Contrato do modelo social: tabelas, enums, vínculos e invariantes."""

    def test_tabelas_registradas(self) -> None:
        assert SOCIAL_TABLES <= set(Base.metadata.tables)

    def test_enums(self) -> None:
        assert [item.value for item in PostAuthorType] == ["user", "system"]
        assert [item.value for item in PostType] == [
            "status",
            "task",
            "badge",
            "project",
            "validation",
        ]
        assert [item.value for item in PostEventType] == [
            "task",
            "badge",
            "project",
            "validation",
        ]

    def test_autoria_tipo_e_vinculo_opcional_com_projeto(self) -> None:
        posts = Base.metadata.tables["posts"]

        assert posts.columns["user_id"].nullable is False
        assert posts.columns["content"].nullable is False
        assert posts.columns["project_id"].nullable is True
        assert posts.columns["author_type"].nullable is False
        assert posts.columns["post_type"].nullable is False
        assert str(posts.columns["author_type"].server_default.arg) == "user"
        assert str(posts.columns["post_type"].server_default.arg) == "status"

    def test_referencia_ao_evento_de_origem(self) -> None:
        posts = Base.metadata.tables["posts"]

        assert posts.columns["event_type"].nullable is True
        assert posts.columns["event_id"].nullable is True
        assert "ck_posts_event_consistency" in _check_names("posts")
        assert "ck_posts_event_type" in _check_names("posts")

    def test_checks_de_autoria_e_tipo(self) -> None:
        checks = _check_names("posts")
        assert {"ck_posts_author_type", "ck_posts_post_type"} <= checks

    def test_comentario_um_nivel_de_resposta(self) -> None:
        comments = Base.metadata.tables["comments"]

        assert comments.columns["parent_id"].nullable is True
        parent_fk = _foreign_key("comments", "parent_id")
        assert parent_fk.target_fullname == "comments.id"
        assert parent_fk.ondelete == "CASCADE"

        configure_mappers()
        assert Comment.replies.property.uselist is True
        assert Comment.parent.property.uselist is False
        assert Comment.replies.property.mapper.class_ is Comment
        assert Comment.parent.property.mapper.class_ is Comment

    def test_curtida_unica_por_usuario_e_publicacao(self) -> None:
        assert _unique_by_name("post_likes") == {"uq_post_likes_post_user": {"post_id", "user_id"}}

    def test_salvamento_unico_por_usuario_e_publicacao(self) -> None:
        assert _unique_by_name("post_bookmarks") == {
            "uq_post_bookmarks_post_user": {"post_id", "user_id"}
        }

    def test_evento_de_atividade_unico(self) -> None:
        posts = Base.metadata.tables["posts"]
        index = next(
            (item for item in posts.indexes if item.name == "uq_posts_event_type_event_id"),
            None,
        )
        assert index is not None
        assert index.unique is True
        assert {column.name for column in index.columns} == {"event_type", "event_id"}

    def test_curtida_de_comentario_unica_por_usuario(self) -> None:
        assert _unique_by_name("comment_likes") == {
            "uq_comment_likes_comment_user": {"comment_id", "user_id"}
        }

    def test_foreign_keys_e_cascatas(self) -> None:
        expected = {
            ("posts", "user_id"): ("usuarios.id", "CASCADE"),
            ("posts", "project_id"): ("boards.id", "SET NULL"),
            ("comments", "post_id"): ("posts.id", "CASCADE"),
            ("comments", "author_id"): ("usuarios.id", "CASCADE"),
            ("comments", "parent_id"): ("comments.id", "CASCADE"),
            ("post_likes", "post_id"): ("posts.id", "CASCADE"),
            ("post_likes", "user_id"): ("usuarios.id", "CASCADE"),
            ("post_bookmarks", "post_id"): ("posts.id", "CASCADE"),
            ("post_bookmarks", "user_id"): ("usuarios.id", "CASCADE"),
            ("comment_likes", "comment_id"): ("comments.id", "CASCADE"),
            ("comment_likes", "user_id"): ("usuarios.id", "CASCADE"),
        }
        for (table, column), (target, ondelete) in expected.items():
            foreign_key = _foreign_key(table, column)
            assert foreign_key.target_fullname == target, (table, column)
            assert foreign_key.ondelete == ondelete, (table, column)


@pytest_asyncio.fixture
async def social_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        # O SQLite não aplica FKs por padrão; habilitamos para refletir o Postgres.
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


async def _post(session: AsyncSession, user: User, **kwargs) -> Post:
    post = Post(user_id=user.id, content="Publicação de teste", **kwargs)
    session.add(post)
    await session.commit()
    await session.refresh(post)
    return post


class TestConstraints:
    """Garante que o banco aplica as invariantes modeladas."""

    async def test_curtida_duplicada_e_rejeitada(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        social_session.add(PostLike(post_id=post.id, user_id=user.id))
        await social_session.commit()

        social_session.add(PostLike(post_id=post.id, user_id=user.id))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_salvamento_duplicado_e_rejeitado(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        social_session.add(PostBookmark(post_id=post.id, user_id=user.id))
        await social_session.commit()

        social_session.add(PostBookmark(post_id=post.id, user_id=user.id))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_curtida_de_comentario_duplicada_e_rejeitada(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        comment = Comment(post_id=post.id, author_id=user.id, content="c")
        social_session.add(comment)
        await social_session.commit()
        await social_session.refresh(comment)
        social_session.add(CommentLike(comment_id=comment.id, user_id=user.id))
        await social_session.commit()

        social_session.add(CommentLike(comment_id=comment.id, user_id=user.id))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_autoria_invalida_e_rejeitada(self, social_session) -> None:
        user = await _user(social_session)
        social_session.add(Post(user_id=user.id, content="x", author_type="bot"))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_tipo_de_publicacao_invalido_e_rejeitado(self, social_session) -> None:
        user = await _user(social_session)
        social_session.add(Post(user_id=user.id, content="x", post_type="memes"))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_evento_exige_tipo_e_referencia_juntos(self, social_session) -> None:
        user = await _user(social_session)
        social_session.add(Post(user_id=user.id, content="x", event_type="task", event_id=None))
        with pytest.raises(IntegrityError):
            await social_session.commit()
        await social_session.rollback()

    async def test_evento_automatico_completo_e_aceito(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(
            social_session,
            user,
            author_type=PostAuthorType.SYSTEM,
            post_type=PostType.TASK,
            event_type=PostEventType.TASK,
            event_id=uuid.uuid4(),
        )

        assert post.author_type == "system"
        assert post.event_type == "task"
        assert post.event_id is not None

    async def test_comentario_aceita_uma_resposta(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        top = Comment(post_id=post.id, author_id=user.id, content="topo")
        social_session.add(top)
        await social_session.commit()
        await social_session.refresh(top)

        reply = Comment(
            post_id=post.id,
            author_id=user.id,
            parent_id=top.id,
            content="resposta",
        )
        social_session.add(reply)
        await social_session.commit()

        assert reply.parent_id == top.id
        assert reply.content == "resposta"

    async def test_excluir_post_remove_comentarios_e_interacoes(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        comment = Comment(post_id=post.id, author_id=user.id, content="c")
        social_session.add_all(
            [
                comment,
                PostLike(post_id=post.id, user_id=user.id),
                PostBookmark(post_id=post.id, user_id=user.id),
            ]
        )
        await social_session.commit()
        await social_session.refresh(comment)
        social_session.add(CommentLike(comment_id=comment.id, user_id=user.id))
        await social_session.commit()

        await social_session.delete(post)
        await social_session.commit()

        for model in (Comment, PostLike, PostBookmark, CommentLike):
            total = await social_session.scalar(select(func.count()).select_from(model))
            assert total == 0, model.__name__

    async def test_excluir_comentario_remove_curtidas(self, social_session) -> None:
        user = await _user(social_session)
        post = await _post(social_session, user)
        comment = Comment(post_id=post.id, author_id=user.id, content="c")
        social_session.add(comment)
        await social_session.commit()
        await social_session.refresh(comment)
        social_session.add(CommentLike(comment_id=comment.id, user_id=user.id))
        await social_session.commit()

        await social_session.delete(comment)
        await social_session.commit()

        total = await social_session.scalar(select(func.count()).select_from(CommentLike))
        assert total == 0

    async def test_remover_autor_remove_publicacoes(self, social_session) -> None:
        user = await _user(social_session)
        await _post(social_session, user)

        await social_session.delete(user)
        await social_session.commit()

        total = await social_session.scalar(select(func.count()).select_from(Post))
        assert total == 0
