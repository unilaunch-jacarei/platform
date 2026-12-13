from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator

from backend.domains.notificacoes.models import NotificacaoTipo
from backend.domains.usuarios.schemas import IdentidadePublicaRead
from backend.durations import as_utc


class NotificacaoActorRead(IdentidadePublicaRead):
    """Autor da ação exibido na notificação, quando houver."""


class NotificacaoRead(BaseModel):
    """Item da lista de notificações com a descrição montada pelo servidor."""

    id: uuid.UUID
    type: NotificacaoTipo
    description: str
    actor: NotificacaoActorRead | None
    count: int
    path: str
    is_read: bool
    created_at: datetime
    read_at: datetime | None

    _normalize_created_at = field_validator("created_at")(as_utc)
    _normalize_read_at = field_validator("read_at")(as_utc)


class NotificacaoPage(BaseModel):
    """Página da lista de notificações com cursor para continuar a navegação."""

    items: list[NotificacaoRead]
    next_cursor: str | None = None
    has_more: bool = False


class NotificacaoContagemRead(BaseModel):
    """Total de notificações não lidas visíveis ao destinatário."""

    unread: int


class NotificacaoMarcadasRead(BaseModel):
    """Quantidade de notificações marcadas como lidas de uma vez."""

    marcadas: int
