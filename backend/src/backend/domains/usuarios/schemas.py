import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.domains.badges.schemas import UserBadgeRead
from backend.domains.loja.schemas import EquipamentosRead
from backend.domains.usuarios.models import PapelConta


class UserRead(schemas.BaseUser[uuid.UUID]):
    nome: str
    papel_conta: PapelConta = PapelConta.DESENVOLVEDOR
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UserCreate(schemas.BaseUserCreate):
    nome: str
    email: EmailStr
    password: str
    papel_conta: PapelConta = PapelConta.DESENVOLVEDOR


class UserUpdate(schemas.BaseUserUpdate):
    nome: str | None = None
    papel_conta: PapelConta | None = None


class PerfilPresencaRead(BaseModel):
    estado: Literal["online", "focado", "invisivel", "offline"]
    atividade: str | None = None
    projeto_id: uuid.UUID | None = None
    ativo: bool = False


class PerfilContadoresRead(BaseModel):
    seguindo: int
    seguidores: int
    projetos: int
    entregas_concluidas: int


class PerfilVinculoRead(BaseModel):
    seguindo: bool
    me_segue: bool
    colegas: bool


class PerfilProjetoRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None = None
    role: str
    state: str
    progress: int
    task_count: int
    done_count: int
    is_lancado: bool


class PerfilTempoResumoRead(BaseModel):
    """Totais de tempo estritamente separados entre Ponto e Companion (ADR 0001)."""

    ponto_seconds: int
    companion_seconds: int


class PerfilAtividadeActorRead(BaseModel):
    id: uuid.UUID
    nome: str | None = None


class PerfilAtividadeItemRead(BaseModel):
    id: str
    source: Literal["projeto", "ponto", "companion"]
    action: str
    board_id: uuid.UUID | None = None
    board_title: str | None = None
    task_id: uuid.UUID | None = None
    task_title: str | None = None
    actor: PerfilAtividadeActorRead | None = None
    detail: str | None = None
    duration_seconds: int | None = None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class HoverCardContadoresRead(BaseModel):
    seguindo: int
    seguidores: int


class HoverCardRead(BaseModel):
    """Payload leve do Card de Perfil — nunca inclui ``email``."""

    id: uuid.UUID
    nome: str
    papel_conta: PapelConta
    presenca: PerfilPresencaRead
    cosmeticos_equipados: EquipamentosRead = Field(default_factory=EquipamentosRead)
    badges_destaque: list[UserBadgeRead] = Field(default_factory=list)
    total_badges: int = 0
    contadores: HoverCardContadoresRead
    vinculo: PerfilVinculoRead


class PerfilPublicoRead(BaseModel):
    """Currículo Vivo público autenticado — nunca inclui ``email``."""

    id: uuid.UUID
    nome: str
    papel_conta: PapelConta
    created_at: datetime | None = None
    presenca: PerfilPresencaRead
    contadores: PerfilContadoresRead
    vinculo: PerfilVinculoRead
    projetos: list[PerfilProjetoRead] = Field(default_factory=list)
    badges: list[UserBadgeRead] = Field(default_factory=list)
    badges_destaque: list[UserBadgeRead] = Field(default_factory=list)
    cosmeticos_equipados: EquipamentosRead = Field(default_factory=EquipamentosRead)
    resumo_tempo: PerfilTempoResumoRead
    atividade_recente: list[PerfilAtividadeItemRead] = Field(default_factory=list)
