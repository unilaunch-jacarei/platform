from __future__ import annotations

import base64
import json
import uuid
from datetime import datetime

from sqlalchemy import Select, delete, func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.boards.dependencies import (
    accessible_board_ids,
    get_user_board_role,
    get_user_board_role_for_board,
    has_board_role,
)
from backend.domains.boards.models import Board, BoardRole
from backend.domains.notificacoes.service import (
    notificar_comentario,
    notificar_curtida,
    notificar_resposta,
)
from backend.domains.social.models import (
    Comment,
    CommentLike,
    Post,
    PostAuthorType,
    PostBookmark,
    PostLike,
    PostType,
    PostVisibility,
)
from backend.domains.social.schemas import (
    CommentCreate,
    CommentPage,
    CommentRead,
    PostAuthorRead,
    PostCreate,
    PostPage,
    PostProjectRead,
    PostRead,
)
from backend.domains.usuarios.models import User
from backend.error import ForbiddenError, NotFoundError, UnprocessableEntityError


def _encode_cursor(created_at: datetime, post_id: uuid.UUID) -> str:
    """Serializa a posição (created_at, id) da última publicação da página."""
    payload = json.dumps({"c": created_at.isoformat(), "i": str(post_id)}, separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Recupera a posição da página anterior a partir do cursor opaco."""
    try:
        payload = json.loads(base64.b64decode(cursor.encode(), altchars=b"-_", validate=True))
        return datetime.fromisoformat(payload["c"]), uuid.UUID(payload["i"])
    except (ValueError, KeyError, TypeError):
        raise UnprocessableEntityError("Cursor de paginação inválido") from None


class SocialManager:
    """Publicações manuais do feed e consulta da timeline."""

    async def create(self, session: AsyncSession, user: User, data: PostCreate) -> PostRead:
        """Publica um texto em nome do usuário autenticado."""
        project: Board | None = None
        if data.project_id is not None:
            project = await session.get(Board, data.project_id)
            if project is None:
                raise NotFoundError("Projeto não encontrado")
            role = await get_user_board_role_for_board(session, project, user)
            if role is None:
                raise ForbiddenError("Você não é membro deste projeto")
            if not has_board_role(role, BoardRole.MEMBER):
                raise ForbiddenError("Seu papel no projeto não permite publicar")

        post = Post(
            user_id=user.id,
            author_type=PostAuthorType.USER,
            post_type=PostType.STATUS,
            content=data.content,
            project_id=data.project_id,
            visibility=(
                PostVisibility.PROJECT if data.project_id is not None else PostVisibility.PUBLIC
            ),
        )
        session.add(post)
        await session.commit()
        await session.refresh(post)

        return self._to_read(
            post, user, project, 0, 0, liked=False, saved=False, authenticated_user=user
        )

    async def list(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int,
        cursor: str | None = None,
        post_type: PostType | None = None,
        project_id: uuid.UUID | None = None,
    ) -> PostPage:
        """Lista a timeline por cursor, da mais recente para a mais antiga."""
        statement = select(Post).options(selectinload(Post.user), selectinload(Post.project))
        if post_type is not None:
            statement = statement.where(Post.post_type == post_type)
        if project_id is not None:
            statement = statement.where(Post.project_id == project_id)
        if not user.is_superuser:
            statement = statement.where(
                or_(
                    Post.visibility == PostVisibility.PUBLIC,
                    Post.project_id.in_(accessible_board_ids(user)),
                )
            )
        if cursor is not None:
            cursor_created_at, cursor_id = _decode_cursor(cursor)
            statement = statement.where(
                tuple_(Post.created_at, Post.id) < (cursor_created_at, cursor_id)
            )
        statement = statement.order_by(Post.created_at.desc(), Post.id.desc())

        return await self._page(session, user, statement, limit)

    async def list_saved(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int,
        cursor: str | None = None,
    ) -> PostPage:
        """Lista as publicações salvas pelo usuário, sem expor as de terceiros."""
        statement = (
            select(Post)
            .join(PostBookmark, PostBookmark.post_id == Post.id)
            .where(PostBookmark.user_id == user.id)
            .options(selectinload(Post.user), selectinload(Post.project))
        )
        if not user.is_superuser:
            statement = statement.where(
                or_(
                    Post.visibility == PostVisibility.PUBLIC,
                    Post.project_id.in_(accessible_board_ids(user)),
                )
            )
        if cursor is not None:
            cursor_created_at, cursor_id = _decode_cursor(cursor)
            statement = statement.where(
                tuple_(Post.created_at, Post.id) < (cursor_created_at, cursor_id)
            )
        statement = statement.order_by(Post.created_at.desc(), Post.id.desc())

        return await self._page(session, user, statement, limit)

    async def delete(self, session: AsyncSession, user: User, post_id: uuid.UUID) -> None:
        """Remove uma publicação manual do próprio autor."""
        post = await session.get(Post, post_id)
        if post is None:
            raise NotFoundError("Publicação não encontrada")
        await self._ensure_visible(session, post, user)
        if post.author_type != PostAuthorType.USER:
            raise ForbiddenError("Publicações automáticas não podem ser excluídas")
        if post.user_id != user.id:
            raise ForbiddenError("Você não pode excluir publicações de outro usuário")

        # SQLite de teste não aplica todas as FKs: apaga dependências antes do POST.
        await session.execute(
            delete(CommentLike).where(
                CommentLike.comment_id.in_(select(Comment.id).where(Comment.post_id == post.id))
            )
        )
        await session.execute(delete(Comment).where(Comment.post_id == post.id))
        await session.execute(delete(PostLike).where(PostLike.post_id == post.id))
        await session.execute(delete(PostBookmark).where(PostBookmark.post_id == post.id))
        await session.execute(delete(Post).where(Post.id == post.id))
        await session.commit()

    async def like(self, session: AsyncSession, user: User, post_id: uuid.UUID) -> PostRead:
        """Registra a curtida do usuário, sem duplicar quando repetida."""
        post = await self._get_post(session, post_id, user, write=True)
        existing = await session.scalar(
            select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == user.id)
        )
        if existing is None:
            session.add(PostLike(post_id=post_id, user_id=user.id))
            await session.flush()
            await notificar_curtida(
                session,
                post_id=post.id,
                recipient_id=post.user_id,
                actor_id=user.id,
            )
            await session.commit()

        return await self._read_one(session, user, post)

    async def unlike(self, session: AsyncSession, user: User, post_id: uuid.UUID) -> PostRead:
        """Desfaz a curtida do usuário, sem erro quando ela não existe."""
        post = await self._get_post(session, post_id, user, write=True)
        like = await session.scalar(
            select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == user.id)
        )
        if like is not None:
            await session.delete(like)
            await session.commit()

        return await self._read_one(session, user, post)

    async def save(self, session: AsyncSession, user: User, post_id: uuid.UUID) -> PostRead:
        """Salva uma publicação para o usuário, sem duplicar quando repetido."""
        post = await self._get_post(session, post_id, user)
        existing = await session.scalar(
            select(PostBookmark).where(
                PostBookmark.post_id == post_id,
                PostBookmark.user_id == user.id,
            )
        )
        if existing is None:
            session.add(PostBookmark(post_id=post_id, user_id=user.id))
            await session.commit()

        return await self._read_one(session, user, post)

    async def unsave(self, session: AsyncSession, user: User, post_id: uuid.UUID) -> PostRead:
        """Desfaz o salvamento do usuário, sem erro quando ele não existe."""
        post = await self._get_post(session, post_id, user)
        bookmark = await session.scalar(
            select(PostBookmark).where(
                PostBookmark.post_id == post_id,
                PostBookmark.user_id == user.id,
            )
        )
        if bookmark is not None:
            await session.delete(bookmark)
            await session.commit()

        return await self._read_one(session, user, post)

    async def create_comment(
        self,
        session: AsyncSession,
        user: User,
        post_id: uuid.UUID,
        data: CommentCreate,
    ) -> CommentRead:
        """Cria um comentário de topo em uma publicação existente."""
        post = await self._get_post(session, post_id, user, write=True)
        comment = Comment(
            post_id=post.id,
            author_id=user.id,
            parent_id=None,
            content=data.content,
        )
        session.add(comment)
        await session.flush()
        await notificar_comentario(
            session,
            post_id=post.id,
            comment_id=comment.id,
            recipient_id=post.user_id,
            actor_id=user.id,
        )
        await session.commit()
        await session.refresh(comment)

        return self._comment_to_read(
            comment, user, likes_count=0, liked=False, authenticated_user=user
        )

    async def create_reply(
        self,
        session: AsyncSession,
        user: User,
        post_id: uuid.UUID,
        comment_id: uuid.UUID,
        data: CommentCreate,
    ) -> CommentRead:
        """Responde um comentário de topo da mesma publicação."""
        await self._get_post(session, post_id, user, write=True)
        parent = await session.get(Comment, comment_id)
        if parent is None:
            raise NotFoundError("Comentário não encontrado")
        if parent.post_id != post_id:
            raise UnprocessableEntityError("Comentário respondido pertence a outra publicação")
        if parent.parent_id is not None:
            raise UnprocessableEntityError("Não é possível responder a uma resposta")

        reply = Comment(
            post_id=parent.post_id,
            author_id=user.id,
            parent_id=parent.id,
            content=data.content,
        )
        session.add(reply)
        await session.flush()
        await notificar_resposta(
            session,
            post_id=parent.post_id,
            reply_id=reply.id,
            recipient_id=parent.author_id,
            actor_id=user.id,
        )
        await session.commit()
        await session.refresh(reply)

        return self._comment_to_read(
            reply, user, likes_count=0, liked=False, authenticated_user=user
        )

    async def list_comments(
        self,
        session: AsyncSession,
        user: User,
        post_id: uuid.UUID,
        *,
        limit: int,
        cursor: str | None = None,
    ) -> CommentPage:
        """Lista comentários de topo por cursor, com as respostas aninhadas."""
        await self._get_post(session, post_id, user)

        statement = (
            select(Comment)
            .where(Comment.post_id == post_id, Comment.parent_id.is_(None))
            .options(selectinload(Comment.author))
        )
        if cursor is not None:
            cursor_created_at, cursor_id = _decode_cursor(cursor)
            statement = statement.where(
                tuple_(Comment.created_at, Comment.id) < (cursor_created_at, cursor_id)
            )
        statement = statement.order_by(Comment.created_at.desc(), Comment.id.desc())
        statement = statement.limit(limit + 1)

        comments = list(await session.scalars(statement))
        has_more = len(comments) > limit
        page_comments = comments[:limit]

        items = await self._comment_reads(session, user, page_comments)
        next_cursor = None
        if has_more and page_comments:
            last = page_comments[-1]
            next_cursor = _encode_cursor(last.created_at, last.id)

        return CommentPage(items=items, next_cursor=next_cursor, has_more=has_more)

    async def like_comment(
        self, session: AsyncSession, user: User, comment_id: uuid.UUID
    ) -> CommentRead:
        """Curte um comentário, sem duplicar quando repetido."""
        comment = await self._get_comment(session, comment_id, user, write=True)
        existing = await session.scalar(
            select(CommentLike).where(
                CommentLike.comment_id == comment_id,
                CommentLike.user_id == user.id,
            )
        )
        if existing is None:
            session.add(CommentLike(comment_id=comment_id, user_id=user.id))
            await session.commit()

        return await self._read_comment(session, user, comment)

    async def unlike_comment(
        self, session: AsyncSession, user: User, comment_id: uuid.UUID
    ) -> CommentRead:
        """Desfaz a curtida do comentário, sem erro quando ela não existe."""
        comment = await self._get_comment(session, comment_id, user, write=True)
        like = await session.scalar(
            select(CommentLike).where(
                CommentLike.comment_id == comment_id,
                CommentLike.user_id == user.id,
            )
        )
        if like is not None:
            await session.delete(like)
            await session.commit()

        return await self._read_comment(session, user, comment)

    async def _get_post(
        self, session: AsyncSession, post_id: uuid.UUID, user: User, *, write: bool = False
    ) -> Post:
        """Carrega a publicação visível para o usuário."""
        post = await session.get(
            Post,
            post_id,
            options=[selectinload(Post.user), selectinload(Post.project)],
        )
        if post is None:
            raise NotFoundError("Publicação não encontrada")
        await self._ensure_visible(session, post, user, write=write)
        return post

    @staticmethod
    async def _ensure_visible(
        session: AsyncSession, post: Post, user: User, *, write: bool = False
    ) -> None:
        """Esconde a publicação de quem não participa do projeto de origem."""
        if user.is_superuser or post.visibility != PostVisibility.PROJECT:
            return
        if post.project_id is None:
            raise NotFoundError("Publicação não encontrada")
        role = await get_user_board_role(session, post.project_id, user)
        if role is None:
            raise NotFoundError("Publicação não encontrada")
        if write and not has_board_role(role, BoardRole.MEMBER):
            raise ForbiddenError("Seu papel no projeto não permite interagir com esta publicação")

    async def _get_comment(
        self, session: AsyncSession, comment_id: uuid.UUID, user: User, *, write: bool = False
    ) -> Comment:
        """Carrega o comentário apenas quando a publicação é visível ao usuário."""
        comment = await session.get(
            Comment,
            comment_id,
            options=[selectinload(Comment.author)],
        )
        if comment is None:
            raise NotFoundError("Comentário não encontrado")
        await self._get_post(session, comment.post_id, user, write=write)
        return comment

    async def _read_one(self, session: AsyncSession, user: User, post: Post) -> PostRead:
        """Monta o card atualizado de uma única publicação."""
        return (await self._reads(session, user, [post]))[0]

    async def _read_comment(
        self,
        session: AsyncSession,
        user: User,
        comment: Comment,
    ) -> CommentRead:
        """Monta o card de um único comentário com a curtida do usuário."""
        likes_count = await session.scalar(
            select(func.count())
            .select_from(CommentLike)
            .where(CommentLike.comment_id == comment.id)
        )
        liked = (
            await session.scalar(
                select(CommentLike.id).where(
                    CommentLike.comment_id == comment.id,
                    CommentLike.user_id == user.id,
                )
            )
            is not None
        )

        return self._comment_to_read(
            comment,
            comment.author,
            likes_count=likes_count or 0,
            liked=liked,
            authenticated_user=user,
        )

    async def _page(
        self,
        session: AsyncSession,
        user: User,
        statement: Select,
        limit: int,
    ) -> PostPage:
        """Executa a consulta paginada por cursor e monta a página de cards."""
        posts = list(await session.scalars(statement.limit(limit + 1)))
        has_more = len(posts) > limit
        page_posts = posts[:limit]

        items = await self._reads(session, user, page_posts)
        next_cursor = None
        if has_more and page_posts:
            last = page_posts[-1]
            next_cursor = _encode_cursor(last.created_at, last.id)

        return PostPage(items=items, next_cursor=next_cursor, has_more=has_more)

    async def _reads(self, session: AsyncSession, user: User, posts: list[Post]) -> list[PostRead]:
        """Monta os cards calculando contagens e flags em poucas consultas."""
        if not posts:
            return []

        post_ids = [post.id for post in posts]
        likes = dict(
            (
                await session.execute(
                    select(PostLike.post_id, func.count())
                    .where(PostLike.post_id.in_(post_ids))
                    .group_by(PostLike.post_id)
                )
            ).all()
        )
        comments = dict(
            (
                await session.execute(
                    select(Comment.post_id, func.count())
                    .where(Comment.post_id.in_(post_ids))
                    .group_by(Comment.post_id)
                )
            ).all()
        )
        liked_ids = set(
            await session.scalars(
                select(PostLike.post_id).where(
                    PostLike.post_id.in_(post_ids),
                    PostLike.user_id == user.id,
                )
            )
        )
        saved_ids = set(
            await session.scalars(
                select(PostBookmark.post_id).where(
                    PostBookmark.post_id.in_(post_ids),
                    PostBookmark.user_id == user.id,
                )
            )
        )

        return [
            self._to_read(
                post,
                post.user,
                post.project,
                likes.get(post.id, 0),
                comments.get(post.id, 0),
                liked=post.id in liked_ids,
                saved=post.id in saved_ids,
                authenticated_user=user,
            )
            for post in posts
        ]

    @staticmethod
    def _to_read(
        post: Post,
        author: User,
        project: Board | None,
        likes_count: int,
        comments_count: int,
        *,
        liked: bool,
        saved: bool,
        authenticated_user: User,
    ) -> PostRead:
        return PostRead(
            id=post.id,
            author_type=post.author_type,
            post_type=post.post_type,
            content=post.content,
            project_id=post.project_id,
            project=PostProjectRead.model_validate(project) if project is not None else None,
            event_type=post.event_type,
            event_id=post.event_id,
            image_url=post.image_url,
            is_edited=post.is_edited,
            author=PostAuthorRead.model_validate(author),
            likes_count=likes_count,
            comments_count=comments_count,
            liked=liked,
            saved=saved,
            is_own=post.author_type == PostAuthorType.USER
            and post.user_id == authenticated_user.id,
            created_at=post.created_at,
            updated_at=post.updated_at,
        )

    @staticmethod
    def _comment_to_read(
        comment: Comment,
        author: User,
        *,
        likes_count: int,
        liked: bool,
        authenticated_user: User,
        replies: list[CommentRead] | None = None,
    ) -> CommentRead:
        return CommentRead(
            id=comment.id,
            post_id=comment.post_id,
            parent_id=comment.parent_id,
            content=comment.content,
            author=PostAuthorRead.model_validate(author),
            likes_count=likes_count,
            liked=liked,
            is_own=comment.author_id == authenticated_user.id,
            replies=replies or [],
            created_at=comment.created_at,
            updated_at=comment.updated_at,
        )

    async def _comment_reads(
        self,
        session: AsyncSession,
        user: User,
        comments: list[Comment],
    ) -> list[CommentRead]:
        """Monta os comentários de topo com as respostas de primeiro nível."""
        if not comments:
            return []

        top_ids = [comment.id for comment in comments]
        replies = list(
            await session.scalars(
                select(Comment)
                .where(Comment.parent_id.in_(top_ids))
                .options(selectinload(Comment.author))
                .order_by(Comment.created_at.asc(), Comment.id.asc())
            )
        )
        comment_ids = [comment.id for comment in comments] + [reply.id for reply in replies]
        likes = dict(
            (
                await session.execute(
                    select(CommentLike.comment_id, func.count())
                    .where(CommentLike.comment_id.in_(comment_ids))
                    .group_by(CommentLike.comment_id)
                )
            ).all()
        )
        liked_ids = set(
            await session.scalars(
                select(CommentLike.comment_id).where(
                    CommentLike.comment_id.in_(comment_ids),
                    CommentLike.user_id == user.id,
                )
            )
        )

        replies_by_parent: dict[uuid.UUID, list[CommentRead]] = {}
        for reply in replies:
            replies_by_parent.setdefault(reply.parent_id, []).append(
                self._comment_to_read(
                    reply,
                    reply.author,
                    likes_count=likes.get(reply.id, 0),
                    liked=reply.id in liked_ids,
                    authenticated_user=user,
                )
            )

        return [
            self._comment_to_read(
                comment,
                comment.author,
                likes_count=likes.get(comment.id, 0),
                liked=comment.id in liked_ids,
                authenticated_user=user,
                replies=replies_by_parent.get(comment.id, []),
            )
            for comment in comments
        ]


social_manager = SocialManager()
