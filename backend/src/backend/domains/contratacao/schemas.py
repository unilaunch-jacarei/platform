"""Schemas da Contratação: Vaga, Constraint e Candidatura."""

import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from backend.domains.boards.schemas import BoardMemberUserRead
from backend.domains.contratacao.models import (
    CandidaturaStatus,
    ConstraintTipo,
)

_DIAS_SEMANA = {
    "seg": "seg",
    "segunda": "seg",
    "segundas": "seg",
    "ter": "ter",
    "terca": "ter",
    "tercas": "ter",
    "qua": "qua",
    "quarta": "qua",
    "quartas": "qua",
    "qui": "qui",
    "quinta": "qui",
    "quintas": "qui",
    "sex": "sex",
    "sexta": "sex",
    "sextas": "sex",
    "sab": "sab",
    "sabado": "sab",
    "sabados": "sab",
    "dom": "dom",
    "domingo": "dom",
    "domingos": "dom",
}

_HORA_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _normalize_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    return " ".join(value.split())


def _normalize_horas(value: str | None) -> str | None:
    """Normaliza "14" para "14:00" para que o schema aceite as duas formas."""
    if value is None:
        return None
    text = value.strip()
    if text.isdigit() and 1 <= len(text) <= 2:
        return f"{int(text):02d}:00"
    return text


def _normalize_dias(value: str | None) -> str | None:
    """Palavra pode vir como CSV ou lista separada por vírgula/pipe."""
    if value is None:
        return None
    itens = [item.strip().lower() for item in re.split(r"[,/|;]+", value) if item.strip()]
    if not itens:
        return None
    return ", ".join(itens)


class ConstraintCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: ConstraintTipo = Field(default=ConstraintTipo.OUTRA)
    descricao: str | None = Field(default=None, max_length=2000)
    horas_por_dia: int | None = Field(default=None, ge=1, le=24)
    horario_inicio: str | None = Field(default=None, max_length=5)
    horario_fim: str | None = Field(default=None, max_length=5)
    dias_semana: str | None = Field(default=None, max_length=100)

    @field_validator("descricao", mode="before")
    @classmethod
    def normalize_descricao(cls, value: str | None) -> str | None:
        return _normalize_text(value)

    @field_validator("horario_inicio", "horario_fim", mode="before")
    @classmethod
    def normalize_horas(cls, value: str | None) -> str | None:
        return _normalize_horas(value)

    @field_validator("dias_semana", mode="before")
    @classmethod
    def normalize_dias(cls, value: str | None) -> str | None:
        return _normalize_dias(value)

    @field_validator("horario_inicio", "horario_fim")
    @classmethod
    def validate_hora(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not _HORA_PATTERN.match(value):
            raise ValueError("Horário deve estar no formato HH:MM")
        return value

    @model_validator(mode="after")
    def validate_dias_semana(self) -> "ConstraintCreate":
        if self.dias_semana is None:
            return self
        for dia in self.dias_semana.split(","):
            nome = dia.strip()
            if nome and nome not in _DIAS_SEMANA:
                raise ValueError(f"Dia da semana inválido: {nome}")
        return self

    @model_validator(mode="after")
    def validate_horario(self) -> "ConstraintCreate":
        if (self.horario_inicio is None) != (self.horario_fim is None):
            raise ValueError("Informe horario_inicio e horario_fim juntos")
        if (
            self.horario_inicio is not None
            and self.horario_fim is not None
            and self.horario_inicio >= self.horario_fim
        ):
            raise ValueError("horario_fim deve ser posterior a horario_inicio")
        return self


class ConstraintUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: ConstraintTipo | None = None
    descricao: str | None = Field(default=None, max_length=2000)
    horas_por_dia: int | None = Field(default=None, ge=1, le=24)
    horario_inicio: str | None = Field(default=None, max_length=5)
    horario_fim: str | None = Field(default=None, max_length=5)
    dias_semana: str | None = Field(default=None, max_length=100)

    @field_validator("descricao", mode="before")
    @classmethod
    def normalize_descricao(cls, value: str | None) -> str | None:
        return _normalize_text(value)

    @field_validator("horario_inicio", "horario_fim", mode="before")
    @classmethod
    def normalize_horas(cls, value: str | None) -> str | None:
        return _normalize_horas(value)

    @field_validator("dias_semana", mode="before")
    @classmethod
    def normalize_dias(cls, value: str | None) -> str | None:
        return _normalize_dias(value)


class ConstraintRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vaga_id: uuid.UUID
    tipo: ConstraintTipo
    descricao: str | None
    horas_por_dia: int | None
    horario_inicio: str | None
    horario_fim: str | None
    dias_semana: str | None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def rotulo(self) -> str:
        """Texto pronto para exibir a Constraint como chip na vitrine."""
        if self.descricao:
            return self.descricao
        if self.tipo == ConstraintTipo.DEDICACAO_EXCLUSIVA_HORAS_DIA and self.horas_por_dia:
            return f"Dedicação exclusiva de {self.horas_por_dia} h/dia"
        if self.tipo == ConstraintTipo.HORARIO_FIXO and self.horario_inicio and self.horario_fim:
            dias = f" nos dias {self.dias_semana}" if self.dias_semana else ""
            return f"Horário fixo {self.horario_inicio}–{self.horario_fim}{dias}"
        return "Constraint"


class VagaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(min_length=1, max_length=255)
    descricao: str | None = Field(default=None, max_length=4000)
    quantidade_pessoas: int = Field(default=1, ge=1, le=999)
    pagamento_por_hora: int = Field(default=0, ge=0)
    desafio: str | None = Field(default=None, max_length=4000)
    prazo_dias: int | None = Field(default=None, ge=1, le=3650)
    constraint: ConstraintCreate | None = None

    @field_validator("titulo", "descricao", "desafio", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return _normalize_text(value)


class VagaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titulo: str | None = Field(default=None, min_length=1, max_length=255)
    descricao: str | None = Field(default=None, max_length=4000)
    quantidade_pessoas: int | None = Field(default=None, ge=1, le=999)
    pagamento_por_hora: int | None = Field(default=None, ge=0)
    desafio: str | None = Field(default=None, max_length=4000)
    prazo_dias: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("titulo", "descricao", "desafio", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return _normalize_text(value)


class VagaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    board_id: uuid.UUID
    titulo: str
    descricao: str | None
    quantidade_pessoas: int
    pagamento_por_hora: int
    desafio: str | None
    prazo_dias: int | None
    constraint: ConstraintRead | None = None
    candidaturas_count: int = 0
    created_at: datetime
    updated_at: datetime


class VitrineVagaBoardRead(BaseModel):
    """Resumo do Projeto que hospeda a Vaga na vitrine."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None = None
    desafio: str | None = None
    prazo_dias: int | None = None
    estado: str


class VitrineVagaRead(BaseModel):
    """Vaga exibida na vitrine pública em Contratação."""

    id: uuid.UUID
    board_id: uuid.UUID
    titulo: str
    descricao: str | None
    quantidade_pessoas: int
    pagamento_por_hora: int
    desafio: str | None
    prazo_dias: int | None
    constraint: ConstraintRead | None = None
    board: VitrineVagaBoardRead
    candidaturas_count: int = 0
    created_at: datetime
    updated_at: datetime


class CandidaturaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mensagem: str | None = Field(default=None, max_length=2000)

    @field_validator("mensagem", mode="before")
    @classmethod
    def normalize_mensagem(cls, value: str | None) -> str | None:
        return _normalize_text(value)


class CandidaturaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vaga_id: uuid.UUID
    candidato_id: uuid.UUID
    mensagem: str | None
    status: CandidaturaStatus
    selecionada_por_id: uuid.UUID | None
    selecionada_em: datetime | None
    candidato: BoardMemberUserRead | None = None
    created_at: datetime
    updated_at: datetime


class CandidatoRead(BaseModel):
    """Inscrito de uma Vaga com o status da Candidatura."""

    candidatura_id: uuid.UUID
    vaga_id: uuid.UUID
    vaga_titulo: str
    candidato: BoardMemberUserRead | None
    status: CandidaturaStatus
    mensagem: str | None
    criado_em: datetime
