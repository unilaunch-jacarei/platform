from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, EmailStr

if TYPE_CHECKING:
    from backend.domains.usuarios.models import User


class UserRead(schemas.BaseUser[uuid.UUID]):
    nome: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UserCreate(schemas.BaseUserCreate):
    nome: str
    email: EmailStr
    password: str


class UserUpdate(schemas.BaseUserUpdate):
    nome: str | None = None


class PerfilCursoRead(BaseModel):
    id: uuid.UUID
    nome: str


class ImagemDePerfilRead(BaseModel):
    versao: str
    atualizado_em: datetime | None = None


def imagem_de_perfil_do_usuario(usuario: User) -> ImagemDePerfilRead | None:
    """Versão publicada da imagem de perfil, única para o Perfil e para a identidade pública."""
    if usuario.imagem_id is None:
        return None
    return ImagemDePerfilRead(
        versao=str(usuario.imagem_id),
        atualizado_em=usuario.imagem_atualizada_em,
    )


def identidade_publica_do_usuario(usuario: User) -> dict[str, object]:
    """Campos da conta expostos ao lado de Quadro, Tarefa, Comentário e Notificação."""
    return {
        "id": usuario.id,
        "email": usuario.email,
        "nome": usuario.nome,
        "imagem": imagem_de_perfil_do_usuario(usuario),
    }


class PerfilRead(BaseModel):
    id: uuid.UUID
    nome: str
    email: str
    curso: PerfilCursoRead | None = None
    semestre: int | None = None
    bio: str | None = None
    imagem: ImagemDePerfilRead | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PerfilUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome: str | None = None
    curso_id: uuid.UUID | None = None
    semestre: int | None = None
    bio: str | None = None
