"""Geração de notificações na transação do evento de origem, sem commit próprio."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.configuracoes.manager import preferencias_manager
from backend.domains.notificacoes.models import (
    Notificacao,
    NotificacaoEvento,
    NotificacaoTipo,
)
from backend.domains.notificacoes.tipos import DEFINICOES

_PREFERENCIA_ATIVA = {
    "interacoes": lambda preferencias: preferencias.notificar_interacoes,
    "badges": lambda preferencias: preferencias.notificar_badges,
    "tarefas": lambda preferencias: preferencias.notificar_tarefas,
}


async def _criar(
    session: AsyncSession,
    *,
    recipient_id: uuid.UUID,
    tipo: NotificacaoTipo,
    actor_id: uuid.UUID | None,
    event_type: NotificacaoEvento | None,
    event_id: uuid.UUID | None,
    board_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    post_id: uuid.UUID | None = None,
) -> Notificacao | None:
    """Cria o item uma única vez, respeitando preferência e autoria."""
    if actor_id is not None and actor_id == recipient_id:
        return None

    preferencias = await preferencias_manager.ler(session, recipient_id)
    if not _PREFERENCIA_ATIVA[DEFINICOES[tipo].grupo](preferencias):
        return None

    existente = await session.scalar(
        select(Notificacao.id).where(
            Notificacao.recipient_id == recipient_id,
            Notificacao.type == tipo,
            Notificacao.event_type == event_type,
            Notificacao.event_id == event_id,
        )
    )
    if existente is not None:
        return None

    notificacao = Notificacao(
        recipient_id=recipient_id,
        type=tipo.value,
        actor_id=actor_id,
        event_type=event_type.value if event_type is not None else None,
        event_id=event_id,
        board_id=board_id,
        task_id=task_id,
        post_id=post_id,
    )
    try:
        async with session.begin_nested():
            session.add(notificacao)
            await session.flush()
    except IntegrityError:
        return None
    return notificacao


async def notificar_comentario(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> Notificacao | None:
    """Notifica o autor da publicação sobre um comentário novo."""
    return await _criar(
        session,
        recipient_id=recipient_id,
        tipo=NotificacaoTipo.COMMENT,
        actor_id=actor_id,
        event_type=NotificacaoEvento.COMMENT,
        event_id=comment_id,
        post_id=post_id,
    )


async def notificar_resposta(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    reply_id: uuid.UUID,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> Notificacao | None:
    """Notifica o autor do comentário respondido."""
    return await _criar(
        session,
        recipient_id=recipient_id,
        tipo=NotificacaoTipo.REPLY,
        actor_id=actor_id,
        event_type=NotificacaoEvento.COMMENT,
        event_id=reply_id,
        post_id=post_id,
    )


async def notificar_curtida(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> Notificacao | None:
    """Agrega a curtida por destinatário e publicação, reabrindo o item."""
    if actor_id == recipient_id:
        return None

    existente = await session.scalar(
        select(Notificacao).where(
            Notificacao.recipient_id == recipient_id,
            Notificacao.type == NotificacaoTipo.LIKE,
            Notificacao.event_type == NotificacaoEvento.POST,
            Notificacao.event_id == post_id,
        )
    )
    if existente is not None:
        preferencias = await preferencias_manager.ler(session, recipient_id)
        if not preferencias.notificar_interacoes:
            return None
        existente.count += 1
        existente.actor_id = actor_id
        existente.read_at = None
        return existente

    return await _criar(
        session,
        recipient_id=recipient_id,
        tipo=NotificacaoTipo.LIKE,
        actor_id=actor_id,
        event_type=NotificacaoEvento.POST,
        event_id=post_id,
        post_id=post_id,
    )


async def notificar_conquista(
    session: AsyncSession,
    *,
    award_id: uuid.UUID,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID | None,
) -> Notificacao | None:
    """Notifica o contemplado pela concessão de uma conquista."""
    return await _criar(
        session,
        recipient_id=recipient_id,
        tipo=NotificacaoTipo.BADGE,
        actor_id=actor_id,
        event_type=NotificacaoEvento.BADGE_AWARD,
        event_id=award_id,
    )


async def notificar_tarefa_atribuida(
    session: AsyncSession,
    *,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> Notificacao | None:
    """Notifica o novo responsável pela tarefa."""
    return await _criar(
        session,
        recipient_id=recipient_id,
        tipo=NotificacaoTipo.TASK_ASSIGNED,
        actor_id=actor_id,
        event_type=NotificacaoEvento.TASK,
        event_id=task_id,
        board_id=board_id,
        task_id=task_id,
    )


async def notificar_tarefa_concluida(
    session: AsyncSession,
    *,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    actor_id: uuid.UUID,
) -> None:
    """Notifica o proprietário e os administradores do quadro."""
    await _notificar_varios(
        session,
        recipients=recipients,
        tipo=NotificacaoTipo.TASK_COMPLETED,
        actor_id=actor_id,
        event_type=NotificacaoEvento.TASK,
        event_id=task_id,
        board_id=board_id,
        task_id=task_id,
    )


async def notificar_comentario_de_tarefa(
    session: AsyncSession,
    *,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    comment_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    actor_id: uuid.UUID,
) -> None:
    """Notifica o responsável e o criador da Tarefa sobre um comentário de topo."""
    await _notificar_conversa_de_tarefa(
        session,
        tipo=NotificacaoTipo.TASK_COMMENT,
        task_id=task_id,
        board_id=board_id,
        comment_id=comment_id,
        recipients=recipients,
        actor_id=actor_id,
    )


async def notificar_resposta_de_tarefa(
    session: AsyncSession,
    *,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    comment_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    actor_id: uuid.UUID,
) -> None:
    """Notifica o autor do Comentário de tarefa respondido."""
    await _notificar_conversa_de_tarefa(
        session,
        tipo=NotificacaoTipo.TASK_REPLY,
        task_id=task_id,
        board_id=board_id,
        comment_id=comment_id,
        recipients=recipients,
        actor_id=actor_id,
    )


async def notificar_mencao_de_tarefa(
    session: AsyncSession,
    *,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    comment_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    actor_id: uuid.UUID,
) -> None:
    """Notifica as pessoas mencionadas no Comentário de tarefa."""
    await _notificar_conversa_de_tarefa(
        session,
        tipo=NotificacaoTipo.TASK_MENTION,
        task_id=task_id,
        board_id=board_id,
        comment_id=comment_id,
        recipients=recipients,
        actor_id=actor_id,
    )


async def _notificar_conversa_de_tarefa(
    session: AsyncSession,
    *,
    tipo: NotificacaoTipo,
    task_id: uuid.UUID,
    board_id: uuid.UUID,
    comment_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    actor_id: uuid.UUID,
) -> None:
    await _notificar_varios(
        session,
        recipients=recipients,
        tipo=tipo,
        actor_id=actor_id,
        event_type=NotificacaoEvento.COMMENT,
        event_id=comment_id,
        board_id=board_id,
        task_id=task_id,
    )


async def _notificar_varios(
    session: AsyncSession,
    *,
    recipients: Iterable[uuid.UUID],
    tipo: NotificacaoTipo,
    actor_id: uuid.UUID | None,
    event_type: NotificacaoEvento,
    event_id: uuid.UUID,
    board_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    post_id: uuid.UUID | None = None,
) -> None:
    for recipient_id in recipients:
        await _criar(
            session,
            recipient_id=recipient_id,
            tipo=tipo,
            actor_id=actor_id,
            event_type=event_type,
            event_id=event_id,
            board_id=board_id,
            task_id=task_id,
            post_id=post_id,
        )
