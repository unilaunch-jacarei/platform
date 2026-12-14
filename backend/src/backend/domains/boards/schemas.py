import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from backend.domains.boards.mentions import mention_display_name
from backend.domains.boards.models import (
    BoardColumnStatus,
    BoardRole,
    Task,
    TaskComment,
    TaskCommentMention,
    TaskPriority,
)
from backend.domains.leads.models import CatalogStatus
from backend.domains.usuarios.models import User
from backend.domains.usuarios.schemas import IdentidadePublicaRead
from backend.durations import as_utc
from backend.markdown import MAX_MARKDOWN_LENGTH, render_markdown

TASK_DESCRIPTION_TOO_LONG = "A descrição pode ter no máximo 20.000 caracteres."

MAX_TASK_COMMENT_LENGTH = 5_000
TASK_COMMENT_TOO_LONG = "O comentário pode ter no máximo 5.000 caracteres."
TASK_COMMENT_EMPTY = "Escreva um comentário."

TASK_REQUIRED_FIELD_MESSAGES = {
    "title": "O título da tarefa não pode ser removido.",
    "column_id": "A coluna da tarefa não pode ser removida.",
    "priority": "A prioridade da tarefa não pode ser removida.",
    "position": "A posição da tarefa não pode ser removida.",
}

MAX_TASK_TECHNOLOGIES = 10


def deduplicate_technology_ids(value: list[uuid.UUID] | None) -> list[uuid.UUID] | None:
    """Remove tecnologias repetidas preservando a ordem e respeita o limite por tarefa."""
    if value is None:
        return None
    unique = list(dict.fromkeys(value))
    if len(unique) > MAX_TASK_TECHNOLOGIES:
        raise ValueError("Selecione no máximo 10 tecnologias.")
    return unique


def normalizar_descricao(value: str | None) -> str | None:
    """Apara as pontas preservando as quebras de linha do markdown."""
    if value is None or not isinstance(value, str):
        return value
    return value.strip()


def recusar_descricao_longa(value: str | None) -> str | None:
    """Recusa descrição acima do limite em vez de truncar markdown."""
    if value is not None and len(value) > MAX_MARKDOWN_LENGTH:
        raise ValueError(TASK_DESCRIPTION_TOO_LONG)
    return value


# --- Member Schemas ---


class BoardMemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    role: BoardRole = Field(default=BoardRole.MEMBER)


class BoardMemberUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: BoardRole


class BoardMemberUserRead(IdentidadePublicaRead):
    """Informações resumidas do usuário ao retornar dados de membro."""


class BoardMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    board_id: uuid.UUID
    user_id: uuid.UUID
    role: BoardRole
    user: BoardMemberUserRead | None = None
    created_at: datetime
    updated_at: datetime


# --- Task Schemas ---


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None)
    assignee_id: uuid.UUID | None = Field(default=None)
    area_id: uuid.UUID | None = Field(default=None)
    technology_ids: list[uuid.UUID] = Field(default_factory=list)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    due_date: datetime | None = Field(default=None)
    position: int = Field(default=0, ge=0)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return " ".join(value.split())

    _normalizar_descricao = field_validator("description", mode="before")(normalizar_descricao)
    _recusar_descricao_longa = field_validator("description", mode="after")(recusar_descricao_longa)
    _deduplicate_technology_ids = field_validator("technology_ids", mode="after")(
        deduplicate_technology_ids
    )


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    assignee_id: uuid.UUID | None = None
    area_id: uuid.UUID | None = None
    technology_ids: list[uuid.UUID] | None = None
    priority: TaskPriority | None = None
    due_date: datetime | None = None
    position: int | None = Field(default=None, ge=0)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return " ".join(value.split())

    _normalizar_descricao = field_validator("description", mode="before")(normalizar_descricao)
    _recusar_descricao_longa = field_validator("description", mode="after")(recusar_descricao_longa)
    _deduplicate_technology_ids = field_validator("technology_ids", mode="after")(
        deduplicate_technology_ids
    )

    @model_validator(mode="after")
    def reject_null_technology_ids(self) -> "TaskUpdate":
        if "technology_ids" in self.model_fields_set and self.technology_ids is None:
            raise ValueError("Envie uma lista de tecnologias; use [] para limpar.")
        return self

    @field_validator("title", "column_id", "priority", "position", mode="after")
    @classmethod
    def reject_null_required(cls, value: object, info: ValidationInfo) -> object:
        """Recusa `null` em campo obrigatório em vez de estourar no banco."""
        if value is None:
            raise ValueError(TASK_REQUIRED_FIELD_MESSAGES[info.field_name])
        return value


class TaskAreaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class TechnologyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class TechnologyAdminRead(TechnologyRead):
    status: CatalogStatus
    merged_into_id: uuid.UUID | None
    reviewed_by_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TechnologyMergeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_id: uuid.UUID


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    column_id: uuid.UUID
    title: str
    description: str | None
    assignee_id: uuid.UUID | None
    priority: TaskPriority
    due_date: datetime | None
    position: int
    completed_at: datetime | None
    moved_at: datetime
    created_at: datetime
    updated_at: datetime
    area: TaskAreaRead | None = None
    technologies: list[TechnologyRead] = Field(default_factory=list)

    _normalize_moved_at = field_validator("moved_at")(as_utc)


class TaskColumnRead(BaseModel):
    """Coluna da tarefa no detalhe, sem as demais tarefas da coluna."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    status: BoardColumnStatus


class TaskDetailRead(TaskRead):
    """Leitura individual da tarefa: coluna e responsável com identidade pública."""

    column: TaskColumnRead
    assignee: BoardMemberUserRead | None = None
    description_html: str | None = None

    @classmethod
    def from_task(cls, task: Task) -> "TaskDetailRead":
        """Renderiza a descrição em markdown sanitizado na leitura."""
        detail = cls.model_validate(task)
        detail.description_html = render_markdown(task.description)
        return detail


class TaskCommentWrite(BaseModel):
    """Corpo do **Comentário de tarefa**: markdown aparado, quebras de linha preservadas."""

    model_config = ConfigDict(extra="forbid")

    content: str

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return value.strip()

    @field_validator("content", mode="after")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value:
            raise ValueError(TASK_COMMENT_EMPTY)
        if len(value) > MAX_TASK_COMMENT_LENGTH:
            raise ValueError(TASK_COMMENT_TOO_LONG)
        return value


class TaskCommentCreate(TaskCommentWrite):
    parent_id: uuid.UUID | None = None


class TaskCommentParentRead(BaseModel):
    """Comentário de topo respondido, com a identidade de quem escreveu."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    author: BoardMemberUserRead | None = None


class TaskCommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    parent_id: uuid.UUID | None
    parent: TaskCommentParentRead | None = None
    content: str
    content_html: str | None = None
    source: str | None = None
    author: BoardMemberUserRead | None = None
    mentions: list[BoardMemberUserRead] = Field(default_factory=list)
    is_own: bool = False
    is_edited: bool = False
    edited_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_validator("mentions", mode="before")
    @classmethod
    def resolve_mentions(cls, value: object) -> object:
        """Troca os vínculos de menção pela identidade pública, em ordem de nome."""
        if not isinstance(value, list):
            return value
        users = [
            mention.user if isinstance(mention, TaskCommentMention) else mention
            for mention in value
            if isinstance(mention, (TaskCommentMention, User))
        ]
        return sorted(
            users,
            key=lambda user: mention_display_name(user.nome, user.email).lower(),
        )

    @classmethod
    def from_comment(cls, comment: TaskComment, viewer_id: uuid.UUID) -> "TaskCommentRead":
        """Renderiza o markdown sanitizado e calcula `is_own` pela sessão."""
        read = cls.model_validate(comment)
        read.content_html = render_markdown(comment.content)
        read.is_own = comment.author_id == viewer_id
        read.is_edited = comment.edited_at is not None
        return read


# --- Column Schemas ---


class BoardColumnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    board_id: uuid.UUID
    name: str = Field(min_length=1, max_length=100)
    status: BoardColumnStatus = Field(default=BoardColumnStatus.BACKLOG)
    position: int = Field(default=0, ge=0)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        return " ".join(value.split())


class BoardColumnUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    status: BoardColumnStatus | None = None
    position: int | None = Field(default=None, ge=0)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return " ".join(value.split())


class BoardColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    board_id: uuid.UUID
    name: str
    status: BoardColumnStatus
    position: int
    tasks: list[TaskRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# --- Board Schemas ---


class BoardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None)

    @field_validator("title", "description", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return " ".join(value.split())


class BoardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None

    @field_validator("title", "description", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return " ".join(value.split())


class BoardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    owner_id: uuid.UUID
    columns: list[BoardColumnRead] = Field(default_factory=list)
    members: list[BoardMemberRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TaskAuditLogResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID | None
    task_title: str | None
    user_id: uuid.UUID
    action: str
    changes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskActivityItemRead(BaseModel):
    """Item da **Atividade da tarefa**: mudança de auditoria ou Comentário de tarefa."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Literal["change", "comment"]
    action: str | None = None
    description: str
    actor: BoardMemberUserRead | None = None
    created_at: datetime


class TaskActivityPage(BaseModel):
    """Página da **Atividade da tarefa** com cursor para continuar a navegação."""

    items: list[TaskActivityItemRead] = Field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False
