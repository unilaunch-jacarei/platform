"""Mapa único de cada tipo de Notificação: grupo de preferência, caminho e descrição."""

import uuid
from dataclasses import dataclass
from typing import Literal

from backend.domains.notificacoes.models import NotificacaoTipo

GrupoDePreferencia = Literal["interacoes", "badges", "tarefas"]


@dataclass(frozen=True)
class DefinicaoDeNotificacao:
    """Descrição com ``{alvo}``: nome da conquista ou título da Tarefa."""

    grupo: GrupoDePreferencia
    caminho: str
    descricao: str


DEFINICOES: dict[NotificacaoTipo, DefinicaoDeNotificacao] = {
    NotificacaoTipo.BADGE: DefinicaoDeNotificacao(
        "badges", "/conquistas", "Você recebeu a conquista “{alvo}”."
    ),
    NotificacaoTipo.COMMENT: DefinicaoDeNotificacao(
        "interacoes", "/comunidade", "Comentou na sua publicação."
    ),
    NotificacaoTipo.REPLY: DefinicaoDeNotificacao(
        "interacoes", "/comunidade", "Respondeu ao seu comentário."
    ),
    NotificacaoTipo.LIKE: DefinicaoDeNotificacao(
        "interacoes", "/comunidade", "Curtiu a sua publicação."
    ),
    NotificacaoTipo.TASK_ASSIGNED: DefinicaoDeNotificacao(
        "tarefas", "/", "Atribuiu a tarefa “{alvo}” a você."
    ),
    NotificacaoTipo.TASK_COMPLETED: DefinicaoDeNotificacao(
        "tarefas", "/", "Concluiu a tarefa “{alvo}”."
    ),
    NotificacaoTipo.TASK_COMMENT: DefinicaoDeNotificacao(
        "tarefas", "/", "Comentou na tarefa “{alvo}”."
    ),
    NotificacaoTipo.TASK_REPLY: DefinicaoDeNotificacao(
        "tarefas", "/", "Respondeu ao seu comentário na tarefa “{alvo}”."
    ),
    NotificacaoTipo.TASK_MENTION: DefinicaoDeNotificacao(
        "tarefas", "/", "Mencionou você na tarefa “{alvo}”."
    ),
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
