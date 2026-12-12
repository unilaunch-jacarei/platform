"""Mapa único de cada tipo de Notificação: grupo de preferência e caminho."""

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
}
