"""Domínio de Notificações.

Os models ficam disponíveis na importação do pacote; o manager e as rotas são
importados diretamente pelos seus módulos para não fechar ciclos entre domínios.
"""

from backend.domains.notificacoes.models import (
    Notificacao,
    NotificacaoEvento,
    NotificacaoTipo,
)

__all__ = ["Notificacao", "NotificacaoEvento", "NotificacaoTipo"]
