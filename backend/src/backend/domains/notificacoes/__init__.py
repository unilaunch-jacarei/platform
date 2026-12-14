"""Domínio de Notificações; os models ficam disponíveis na importação do pacote."""

from backend.domains.notificacoes.models import (
    Notificacao,
    NotificacaoEvento,
    NotificacaoTipo,
)

__all__ = ["Notificacao", "NotificacaoEvento", "NotificacaoTipo"]
