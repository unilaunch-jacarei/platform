"""Leitura e marcação de lidas das notificações do destinatário."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Select, and_, func, or_, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.badges.models import Badge, UserBadge
from backend.domains.boards.dependencies import accessible_board_ids, visible_board_ids
from backend.domains.boards.models import Task
from backend.domains.notificacoes.models import Notificacao, NotificacaoTipo
from backend.domains.notificacoes.schemas import (
    NotificacaoActorRead,
    NotificacaoPage,
    NotificacaoRead,
)
from backend.domains.notificacoes.tipos import caminho_da_notificacao
from backend.domains.social.models import Post, PostVisibility
from backend.domains.usuarios.models import User
from backend.error import NotFoundError
from backend.pagination import decode_cursor, encode_cursor

_TIPOS_DE_PUBLICACAO = (
    NotificacaoTipo.COMMENT,
    NotificacaoTipo.REPLY,
    NotificacaoTipo.LIKE,
)

_TIPOS_DE_TAREFA = (
    NotificacaoTipo.TASK_ASSIGNED,
    NotificacaoTipo.TASK_COMPLETED,
    NotificacaoTipo.TASK_COMMENT,
    NotificacaoTipo.TASK_REPLY,
    NotificacaoTipo.TASK_MENTION,
)


class NotificacaoManager:
    """Lista, conta e marca como lidas apenas as notificações do destinatário."""

    async def list(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int,
        cursor: str | None = None,
    ) -> NotificacaoPage:
        """Lista as notificações visíveis, da mais recente para a mais antiga."""
        statement = (
            select(Notificacao)
            .options(selectinload(Notificacao.actor))
            .where(Notificacao.recipient_id == user.id, self._visibilidade(user))
        )
        if cursor is not None:
            cursor_created_at, cursor_id = decode_cursor(cursor)
            statement = statement.where(
                tuple_(Notificacao.created_at, Notificacao.id) < (cursor_created_at, cursor_id)
            )
        statement = statement.order_by(Notificacao.created_at.desc(), Notificacao.id.desc()).limit(
            limit + 1
        )

        notificacoes = list(await session.scalars(statement))
        has_more = len(notificacoes) > limit
        page = notificacoes[:limit]

        next_cursor = None
        if has_more and page:
            last = page[-1]
            next_cursor = encode_cursor(last.created_at, last.id)

        return NotificacaoPage(
            items=await self._to_reads(session, page),
            next_cursor=next_cursor,
            has_more=has_more,
        )

    async def unread_count(self, session: AsyncSession, user: User) -> int:
        """Conta as notificações visíveis ainda não lidas do destinatário."""
        total = await session.scalar(
            select(func.count())
            .select_from(Notificacao)
            .where(
                Notificacao.recipient_id == user.id,
                Notificacao.read_at.is_(None),
                self._visibilidade(user),
            )
        )
        return int(total or 0)

    async def mark_read(
        self, session: AsyncSession, user: User, notificacao_id: uuid.UUID
    ) -> NotificacaoRead:
        """Marca uma notificação visível do próprio destinatário como lida."""
        notificacao = await session.scalar(
            select(Notificacao)
            .options(selectinload(Notificacao.actor))
            .where(
                Notificacao.id == notificacao_id,
                Notificacao.recipient_id == user.id,
                self._visibilidade(user),
            )
        )
        if notificacao is None:
            raise NotFoundError("Notificação não encontrada")

        if notificacao.read_at is None:
            notificacao.read_at = datetime.now(UTC)
            await session.commit()

        return (await self._to_reads(session, [notificacao]))[0]

    async def mark_all_read(self, session: AsyncSession, user: User) -> int:
        """Marca como lidas todas as notificações visíveis ainda não lidas."""
        result = await session.execute(
            update(Notificacao)
            .where(
                Notificacao.recipient_id == user.id,
                Notificacao.read_at.is_(None),
                self._visibilidade(user),
            )
            .values(read_at=datetime.now(UTC))
        )
        await session.commit()
        return int(result.rowcount or 0)

    @staticmethod
    def _visibilidade(user: User) -> Select:
        """Condição que recalcula o acesso ao quadro e à publicação de origem."""
        post_visivel = select(Post.id).where(Post.id == Notificacao.post_id)
        if not user.is_superuser:
            post_visivel = post_visivel.where(
                or_(
                    Post.visibility == PostVisibility.PUBLIC,
                    Post.project_id.in_(accessible_board_ids(user)),
                )
            )

        tarefa_visivel = select(Task.id).where(Task.id == Notificacao.task_id)
        condicao_do_quadro = and_(
            Notificacao.board_id.is_not(None),
            Notificacao.board_id.in_(visible_board_ids(user)),
        )

        conquista_visivel = select(UserBadge.id).where(UserBadge.id == Notificacao.event_id)

        return or_(
            and_(Notificacao.type == NotificacaoTipo.BADGE, conquista_visivel.exists()),
            and_(Notificacao.type.in_(_TIPOS_DE_PUBLICACAO), post_visivel.exists()),
            and_(
                Notificacao.type.in_(_TIPOS_DE_TAREFA),
                condicao_do_quadro,
                tarefa_visivel.exists(),
            ),
        )

    async def _to_reads(
        self, session: AsyncSession, notificacoes: list[Notificacao]
    ) -> list[NotificacaoRead]:
        """Monta a descrição de cada item com os alvos carregados em lote."""
        award_ids = {
            item.event_id
            for item in notificacoes
            if item.type == NotificacaoTipo.BADGE and item.event_id is not None
        }
        task_ids = {
            item.task_id
            for item in notificacoes
            if item.type in _TIPOS_DE_TAREFA and item.task_id is not None
        }

        badge_names: dict[uuid.UUID, str] = {}
        if award_ids:
            rows = await session.execute(
                select(UserBadge.id, Badge.name)
                .join(Badge, Badge.id == UserBadge.badge_id)
                .where(UserBadge.id.in_(award_ids))
            )
            badge_names = dict(rows.tuples().all())

        task_titles: dict[uuid.UUID, str] = {}
        if task_ids:
            rows = await session.execute(select(Task.id, Task.title).where(Task.id.in_(task_ids)))
            task_titles = dict(rows.tuples().all())

        return [self._to_read(item, badge_names, task_titles) for item in notificacoes]

    @staticmethod
    def _to_read(
        notificacao: Notificacao,
        badge_names: dict[uuid.UUID, str],
        task_titles: dict[uuid.UUID, str],
    ) -> NotificacaoRead:
        tipo = NotificacaoTipo(notificacao.type)
        return NotificacaoRead(
            id=notificacao.id,
            type=tipo,
            description=NotificacaoManager._descricao(notificacao, tipo, badge_names, task_titles),
            actor=(
                NotificacaoActorRead.model_validate(notificacao.actor)
                if notificacao.actor is not None
                else None
            ),
            count=notificacao.count,
            path=caminho_da_notificacao(tipo, notificacao.board_id, notificacao.task_id),
            is_read=notificacao.read_at is not None,
            created_at=notificacao.created_at,
            read_at=notificacao.read_at,
        )

    @staticmethod
    def _descricao(
        notificacao: Notificacao,
        tipo: NotificacaoTipo,
        badge_names: dict[uuid.UUID, str],
        task_titles: dict[uuid.UUID, str],
    ) -> str:
        if tipo == NotificacaoTipo.BADGE:
            nome = badge_names.get(notificacao.event_id, "conquista")
            return f"Você recebeu a conquista “{nome}”."
        if tipo == NotificacaoTipo.COMMENT:
            return "Comentou na sua publicação."
        if tipo == NotificacaoTipo.REPLY:
            return "Respondeu ao seu comentário."
        if tipo == NotificacaoTipo.LIKE:
            return "Curtiu a sua publicação."
        titulo = task_titles.get(notificacao.task_id, "tarefa")
        if tipo == NotificacaoTipo.TASK_ASSIGNED:
            return f"Atribuiu a tarefa “{titulo}” a você."
        if tipo == NotificacaoTipo.TASK_COMPLETED:
            return f"Concluiu a tarefa “{titulo}”."
        if tipo == NotificacaoTipo.TASK_COMMENT:
            return f"Comentou na tarefa “{titulo}”."
        if tipo == NotificacaoTipo.TASK_REPLY:
            return f"Respondeu ao seu comentário na tarefa “{titulo}”."
        return f"Mencionou você na tarefa “{titulo}”."


notificacao_manager = NotificacaoManager()
