from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from backend.domains.notificacoes.models import NotificacaoTipo
from backend.domains.usuarios.models import User
from backend.domains.usuarios.schemas import ImagemDePerfilRead, identidade_publica_do_usuario
from backend.durations import as_utc


class NotificacaoActorRead(BaseModel):
    """Autor da ação exibido na notificação, quando houver."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    email: str
    imagem: ImagemDePerfilRead | None = None

    @model_validator(mode="before")
    @classmethod
    def ler_imagem_do_usuario(cls, value: object) -> object:
        """A versão da imagem vem do modelo de usuário, não de um campo da resposta."""
        if isinstance(value, User):
            return identidade_publica_do_usuario(value)
        return value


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
