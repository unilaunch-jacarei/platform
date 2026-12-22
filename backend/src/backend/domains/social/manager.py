from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.boards.models import Board, BoardMember
from backend.domains.conexoes.models import Conexao
from backend.domains.loja.schemas import EquipamentosRead
from backend.domains.social.models import (
    SocialComment,
    SocialLike,
    SocialPost,
    SocialSave,
    utcnow,
)
from backend.domains.social.schemas import (
    SocialAuthorRead,
    SocialBoardRead,
    SocialCommentRead,
    SocialFeedFilter,
    SocialFeedRead,
    SocialHistoryRead,
    SocialPostInteractionRead,
    SocialPostRead,
)
from backend.domains.usuarios.models import User
from backend.error import BadRequestError, ForbiddenError, NotFoundError

_DEFAULT_LIMIT = 30
_MAX_LIMIT = 100


def _empty_equipped() -> EquipamentosRead:
    return EquipamentosRead()


class SocialManager:
    """Regras do feed social: visibilidade por Projeto, CRUD e interações.

    Publicações sem ``board_id`` são visíveis a qualquer autenticado. As
    vinculadas a um Projeto só são visíveis a Membros do Projeto e ao
    Moderador (``is_superuser``). Interações em publicações invisíveis
    respondem como recurso inexistente para não vazar a existência delas.
    """

    async def _accessible_board_ids(
        self, session: AsyncSession, user: User
    ) -> set[uuid.UUID]:
        if user.is_superuser:
            return set(await session.scalars(select(Board.id)))
        member_board_ids = select(BoardMember.board_id).where(BoardMember.user_id == user.id)
        statement = select(Board.id).where(
            or_(Board.owner_id == user.id, Board.id.in_(member_board_ids))
        )
        return set(await session.scalars(statement))

    async def _get_visible_post(
        self,
        session: AsyncSession,
        viewer: User,
        post_id: uuid.UUID,
        accessible: set[uuid.UUID] | None = None,
    ) -> SocialPost:
        post = await session.get(SocialPost, post_id)
        if post is None:
            raise NotFoundError("Publicação não encontrada")
        boards = accessible if accessible is not None else await self._accessible_board_ids(
            session, viewer
        )
        if post.board_id is not None and post.board_id not in boards:
            raise NotFoundError("Publicação não encontrada")
        return post

    async def _equipped_for_authors(
        self, session: AsyncSession, author_ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, EquipamentosRead]:
        empty = {author_id: _empty_equipped() for author_id in author_ids}
        if not author_ids:
            return {}
        try:
            from backend.domains.loja.manager import loja_manager

            async with session.begin_nested():
                raw = await loja_manager.get_equipped_map_batch(session, list(author_ids))
        except Exception:
            # Cosméticos são um enriquecimento defensivo: o feed não pode cair
            # se a Loja estiver indisponível ou o schema ainda não existir.
            return empty
        result: dict[uuid.UUID, EquipamentosRead] = {}
        for author_id in author_ids:
            try:
                result[author_id] = EquipamentosRead(**(raw.get(author_id) or {}))
            except Exception:
                result[author_id] = _empty_equipped()
        return result

    async def _author_summary(
        self,
        author_id: uuid.UUID,
        users: dict[uuid.UUID, User],
        equipped: dict[uuid.UUID, EquipamentosRead],
    ) -> SocialAuthorRead:
        user = users.get(author_id)
        return SocialAuthorRead(
            id=author_id,
            nome=(user.nome or None) if user is not None else None,
            papel_conta=(user.papel_conta or None) if user is not None else None,
            cosmeticos_equipados=equipped.get(author_id, _empty_equipped()),
        )

    async def _users_by_id(
        self, session: AsyncSession, user_ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, User]:
        if not user_ids:
            return {}
        return {
            user.id: user
            for user in await session.scalars(select(User).where(User.id.in_(user_ids)))
        }

    async def _serialize_posts(
        self,
        session: AsyncSession,
        viewer: User,
        posts: list[SocialPost],
    ) -> list[SocialPostRead]:
        if not posts:
            return []
        post_ids = [post.id for post in posts]
        author_ids = {post.author_id for post in posts}
        board_ids = {post.board_id for post in posts if post.board_id is not None}

        users = await self._users_by_id(session, author_ids)
        equipped = await self._equipped_for_authors(session, author_ids)

        boards: dict[uuid.UUID, str] = {}
        if board_ids:
            rows = await session.execute(
                select(Board.id, Board.title).where(Board.id.in_(board_ids))
            )
            boards = {board_id: title for board_id, title in rows.all()}

        likes_counts = await self._count_grouped(session, SocialLike, post_ids)
        saves_counts = await self._count_grouped(session, SocialSave, post_ids)
        comments_counts = await self._count_grouped(session, SocialComment, post_ids)

        liked_ids = set(
            await session.scalars(
                select(SocialLike.post_id).where(
                    SocialLike.post_id.in_(post_ids), SocialLike.user_id == viewer.id
                )
            )
        )
        saved_ids = set(
            await session.scalars(
                select(SocialSave.post_id).where(
                    SocialSave.post_id.in_(post_ids), SocialSave.user_id == viewer.id
                )
            )
        )

        items: list[SocialPostRead] = []
        for post in posts:
            board = None
            if post.board_id is not None and post.board_id in boards:
                board = SocialBoardRead(id=post.board_id, title=boards[post.board_id])
            items.append(
                SocialPostRead(
                    id=post.id,
                    author=await self._author_summary(post.author_id, users, equipped),
                    board=board,
                    content=post.content,
                    created_at=post.created_at,
                    updated_at=post.updated_at,
                    likes_count=likes_counts.get(post.id, 0),
                    saves_count=saves_counts.get(post.id, 0),
                    comments_count=comments_counts.get(post.id, 0),
                    liked=post.id in liked_ids,
                    saved=post.id in saved_ids,
                    can_delete=viewer.is_superuser or post.author_id == viewer.id,
                )
            )
        return items

    async def _count_grouped(
        self,
        session: AsyncSession,
        model: type[SocialLike] | type[SocialSave] | type[SocialComment],
        post_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, int]:
        rows = await session.execute(
            select(model.post_id, func.count(model.id))
            .where(model.post_id.in_(post_ids))
            .group_by(model.post_id)
        )
        return {post_id: int(count) for post_id, count in rows.all()}

    async def list_feed(
        self,
        session: AsyncSession,
        viewer: User,
        filtro: SocialFeedFilter = "tudo",
        limit: int = _DEFAULT_LIMIT,
    ) -> SocialFeedRead:
        safe_limit = max(1, min(limit, _MAX_LIMIT))
        statement = await self._visible_posts(session, viewer)

        if filtro == "seguindo":
            following_ids = select(Conexao.seguido_id).where(Conexao.seguidor_id == viewer.id)
            statement = statement.where(SocialPost.author_id.in_(following_ids))
        elif filtro == "salvos":
            saved_post_ids = select(SocialSave.post_id).where(SocialSave.user_id == viewer.id)
            statement = statement.where(SocialPost.id.in_(saved_post_ids))

        statement = statement.order_by(
            SocialPost.created_at.desc(), SocialPost.id.desc()
        ).limit(safe_limit)
        posts = list(await session.scalars(statement))
        items = await self._serialize_posts(session, viewer, posts)
        return SocialFeedRead(items=items)

    async def read_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostRead:
        post = await self._get_visible_post(session, viewer, post_id)
        items = await self._serialize_posts(session, viewer, [post])
        return items[0]

    async def _visible_posts(
        self, session: AsyncSession, viewer: User
    ) -> Select[tuple[SocialPost]]:
        accessible = await self._accessible_board_ids(session, viewer)
        return select(SocialPost).where(
            or_(SocialPost.board_id.is_(None), SocialPost.board_id.in_(accessible))
        )

    async def list_history(
        self, session: AsyncSession, viewer: User, *, limit: int, page: int
    ) -> SocialHistoryRead:
        statement = (await self._visible_posts(session, viewer)).where(
            SocialPost.author_id == viewer.id
        )
        total = await session.scalar(statement.with_only_columns(func.count())) or 0
        last_page = max(1, (total + limit - 1) // limit)
        page = min(page, last_page)
        posts = list(
            await session.scalars(
                statement.order_by(SocialPost.created_at.desc(), SocialPost.id.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
        )
        items = await self._serialize_posts(session, viewer, posts)
        return SocialHistoryRead(items=items, total=total, page=page)

    async def create_post(
        self,
        session: AsyncSession,
        viewer: User,
        *,
        content: str,
        board_id: uuid.UUID | None = None,
    ) -> SocialPostRead:
        if board_id is not None:
            board = await session.get(Board, board_id)
            if board is None:
                raise NotFoundError("Projeto não encontrado")
            if not viewer.is_superuser:
                membership = await session.scalar(
                    select(BoardMember.id).where(
                        BoardMember.board_id == board_id,
                        BoardMember.user_id == viewer.id,
                    )
                )
                if board.owner_id != viewer.id and membership is None:
                    raise ForbiddenError(
                        "Você precisa ser Membro do Projeto para publicar nele"
                    )

        now = utcnow()
        post = SocialPost(
            author_id=viewer.id,
            board_id=board_id,
            content=content,
            created_at=now,
            updated_at=now,
        )
        session.add(post)
        await session.commit()
        await session.refresh(post)
        items = await self._serialize_posts(session, viewer, [post])
        return items[0]

    async def delete_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> None:
        accessible = await self._accessible_board_ids(session, viewer)
        post = await self._get_visible_post(session, viewer, post_id, accessible)
        if post.author_id != viewer.id and not viewer.is_superuser:
            raise ForbiddenError(
                "Apenas o autor ou o Moderador podem excluir esta publicação"
            )

        # Remove explicitamente em cascata para não depender de PRAGMA/FK no SQLite.
        await session.execute(
            update(SocialComment)
            .where(SocialComment.post_id == post.id)
            .values(parent_id=None)
        )
        await session.execute(delete(SocialLike).where(SocialLike.post_id == post.id))
        await session.execute(delete(SocialSave).where(SocialSave.post_id == post.id))
        await session.execute(delete(SocialComment).where(SocialComment.post_id == post.id))
        await session.delete(post)
        await session.commit()

    async def _interaction_read(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostInteractionRead:
        likes_count = int(
            await session.scalar(
                select(func.count(SocialLike.id)).where(SocialLike.post_id == post_id)
            )
            or 0
        )
        saves_count = int(
            await session.scalar(
                select(func.count(SocialSave.id)).where(SocialSave.post_id == post_id)
            )
            or 0
        )
        comments_count = int(
            await session.scalar(
                select(func.count(SocialComment.id)).where(SocialComment.post_id == post_id)
            )
            or 0
        )
        liked = (
            await session.scalar(
                select(SocialLike.id).where(
                    SocialLike.post_id == post_id, SocialLike.user_id == viewer.id
                )
            )
            is not None
        )
        saved = (
            await session.scalar(
                select(SocialSave.id).where(
                    SocialSave.post_id == post_id, SocialSave.user_id == viewer.id
                )
            )
            is not None
        )
        return SocialPostInteractionRead(
            post_id=post_id,
            liked=liked,
            saved=saved,
            likes_count=likes_count,
            saves_count=saves_count,
            comments_count=comments_count,
        )

    async def like_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostInteractionRead:
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, post_id, accessible)
        existing = await session.scalar(
            select(SocialLike.id).where(
                SocialLike.post_id == post_id, SocialLike.user_id == viewer.id
            )
        )
        if existing is None:
            session.add(SocialLike(post_id=post_id, user_id=viewer.id, created_at=utcnow()))
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
        return await self._interaction_read(session, viewer, post_id)

    async def unlike_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostInteractionRead:
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, post_id, accessible)
        await session.execute(
            delete(SocialLike).where(
                SocialLike.post_id == post_id, SocialLike.user_id == viewer.id
            )
        )
        await session.commit()
        return await self._interaction_read(session, viewer, post_id)

    async def save_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostInteractionRead:
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, post_id, accessible)
        existing = await session.scalar(
            select(SocialSave.id).where(
                SocialSave.post_id == post_id, SocialSave.user_id == viewer.id
            )
        )
        if existing is None:
            session.add(SocialSave(post_id=post_id, user_id=viewer.id, created_at=utcnow()))
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
        return await self._interaction_read(session, viewer, post_id)

    async def unsave_post(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> SocialPostInteractionRead:
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, post_id, accessible)
        await session.execute(
            delete(SocialSave).where(
                SocialSave.post_id == post_id, SocialSave.user_id == viewer.id
            )
        )
        await session.commit()
        return await self._interaction_read(session, viewer, post_id)

    async def _serialize_comment(
        self,
        session: AsyncSession,
        viewer: User,
        comment: SocialComment,
        users: dict[uuid.UUID, User] | None = None,
        equipped: dict[uuid.UUID, EquipamentosRead] | None = None,
    ) -> SocialCommentRead:
        if users is None:
            users = await self._users_by_id(session, {comment.author_id})
        if equipped is None:
            equipped = await self._equipped_for_authors(session, {comment.author_id})
        return SocialCommentRead(
            id=comment.id,
            post_id=comment.post_id,
            parent_id=comment.parent_id,
            author=await self._author_summary(comment.author_id, users, equipped),
            content=comment.content,
            created_at=comment.created_at,
            updated_at=comment.updated_at,
            can_delete=viewer.is_superuser or comment.author_id == viewer.id,
        )

    async def list_comments(
        self, session: AsyncSession, viewer: User, post_id: uuid.UUID
    ) -> list[SocialCommentRead]:
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, post_id, accessible)
        comments = list(
            await session.scalars(
                select(SocialComment)
                .where(SocialComment.post_id == post_id)
                .order_by(SocialComment.created_at.asc(), SocialComment.id.asc())
            )
        )
        if not comments:
            return []
        author_ids = {comment.author_id for comment in comments}
        users = await self._users_by_id(session, author_ids)
        equipped = await self._equipped_for_authors(session, author_ids)
        return [
            await self._serialize_comment(session, viewer, comment, users, equipped)
            for comment in comments
        ]

    async def create_comment(
        self,
        session: AsyncSession,
        viewer: User,
        post_id: uuid.UUID,
        *,
        content: str,
        parent_id: uuid.UUID | None = None,
    ) -> SocialCommentRead:
        accessible = await self._accessible_board_ids(session, viewer)
        post = await self._get_visible_post(session, viewer, post_id, accessible)
        if parent_id is not None:
            parent = await session.get(SocialComment, parent_id)
            if parent is None:
                raise NotFoundError("Comentário pai não encontrado")
            if parent.post_id != post.id:
                raise BadRequestError(
                    "O comentário pai não pertence a esta publicação"
                )
        now = utcnow()
        comment = SocialComment(
            post_id=post.id,
            parent_id=parent_id,
            author_id=viewer.id,
            content=content,
            created_at=now,
            updated_at=now,
        )
        session.add(comment)
        await session.commit()
        await session.refresh(comment)
        return await self._serialize_comment(session, viewer, comment)

    async def delete_comment(
        self, session: AsyncSession, viewer: User, comment_id: uuid.UUID
    ) -> None:
        comment = await session.get(SocialComment, comment_id)
        if comment is None:
            raise NotFoundError("Comentário não encontrado")
        accessible = await self._accessible_board_ids(session, viewer)
        await self._get_visible_post(session, viewer, comment.post_id, accessible)
        if comment.author_id != viewer.id and not viewer.is_superuser:
            raise ForbiddenError(
                "Apenas o autor ou o Moderador podem excluir este comentário"
            )

        siblings = (
            await session.execute(
                select(SocialComment.id, SocialComment.parent_id).where(
                    SocialComment.post_id == comment.post_id
                )
            )
        ).all()
        children: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        for sibling_id, parent_id in siblings:
            if parent_id is not None:
                children[parent_id].append(sibling_id)

        to_delete: set[uuid.UUID] = {comment.id}
        stack = [comment.id]
        while stack:
            current = stack.pop()
            for child_id in children.get(current, []):
                if child_id not in to_delete:
                    to_delete.add(child_id)
                    stack.append(child_id)

        await session.execute(
            update(SocialComment)
            .where(SocialComment.id.in_(to_delete))
            .values(parent_id=None)
        )
        await session.execute(delete(SocialComment).where(SocialComment.id.in_(to_delete)))
        await session.commit()


social_manager = SocialManager()
