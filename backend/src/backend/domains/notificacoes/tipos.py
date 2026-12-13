"""Mapa único de cada tipo de Notificação: grupo de preferência e caminho."""

import uuid
from dataclasses import dataclass
from typing import Literal

from backend.domains.notificacoes.models import NotificacaoTipo

GrupoDePreferencia = Literal["interacoes", "badges", "tarefas"]


@dataclass(frozen=True)
class DefinicaoDeNotificacao:
    grupo: GrupoDePreferencia
    caminho: str


DEFINICOES: dict[NotificacaoTipo, DefinicaoDeNotificacao] = {
    NotificacaoTipo.BADGE: DefinicaoDeNotificacao("badges", "/conquistas"),
    NotificacaoTipo.COMMENT: DefinicaoDeNotificacao("interacoes", "/comunidade"),
    NotificacaoTipo.REPLY: DefinicaoDeNotificacao("interacoes", "/comunidade"),
    NotificacaoTipo.LIKE: DefinicaoDeNotificacao("interacoes", "/comunidade"),
    NotificacaoTipo.TASK_ASSIGNED: DefinicaoDeNotificacao("tarefas", "/"),
    NotificacaoTipo.TASK_COMPLETED: DefinicaoDeNotificacao("tarefas", "/"),
    NotificacaoTipo.TASK_COMMENT: DefinicaoDeNotificacao("tarefas", "/"),
    NotificacaoTipo.TASK_REPLY: DefinicaoDeNotificacao("tarefas", "/"),
    NotificacaoTipo.TASK_MENTION: DefinicaoDeNotificacao("tarefas", "/"),
}

_TIPOS_QUE_ABREM_A_TAREFA = frozenset(
    {
        NotificacaoTipo.TASK_ASSIGNED,
        NotificacaoTipo.TASK_COMPLETED,
        NotificacaoTipo.TASK_COMMENT,
        NotificacaoTipo.TASK_REPLY,
        NotificacaoTipo.TASK_MENTION,
    }
)


def caminho_da_notificacao(
    tipo: NotificacaoTipo,
    board_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
) -> str:
    """Caminho de destino; a Notificação de Tarefa abre o drawer pelo deep link."""
    if tipo in _TIPOS_QUE_ABREM_A_TAREFA and board_id is not None and task_id is not None:
        return f"/?board={board_id}&task={task_id}"
    return DEFINICOES[tipo].caminho
