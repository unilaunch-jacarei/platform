import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.domains.presenca.models import EstadoPresenca

EstadoPresencaPublico = Literal["online", "focado", "offline"]


class PresencaRead(BaseModel):
    """Presença do próprio usuário: apenas o estado escolhido."""

    estado: EstadoPresenca


class PresencaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: EstadoPresenca


class PresencaPing(BaseModel):
    """Heartbeat autenticado informando atividade e Projeto atual (opcionais)."""

    model_config = ConfigDict(extra="forbid")

    atividade: str | None = Field(default=None, max_length=255)
    projeto_id: uuid.UUID | None = None


class PresencaPingRead(BaseModel):
    ok: bool = True
    visto_em: datetime


class PresencaAtivoRead(BaseModel):
    """Presença pública de uma Conexão ou colega de Projeto (nunca expõe e-mail)."""

    usuario_id: uuid.UUID
    nome: str
    papel_conta: str
    estado: EstadoPresencaPublico
    ativo: bool
    atividade: str | None = None
    projeto_id: uuid.UUID | None = None
    projeto_titulo: str | None = None
    visto_em: datetime | None = None
    seguindo: bool = False
    me_segue: bool = False
    colega: bool = False
