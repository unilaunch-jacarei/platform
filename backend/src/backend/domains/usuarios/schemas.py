from __future__ import annotations

import uuid
from datetime import datetime

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, EmailStr, model_validator

from backend.domains.usuarios.models import User


class UserRead(schemas.BaseUser[uuid.UUID]):
    nome: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    imagem: ImagemDePerfilRead | None = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def ler_imagem_do_usuario(cls, value: object) -> object:
        """Expõe a versão da imagem de perfil também na sessão da barra superior."""
        if isinstance(value, User):
            return {
                "id": value.id,
                "email": value.email,
                "is_active": value.is_active,
                "is_superuser": value.is_superuser,
                "is_verified": value.is_verified,
                "nome": value.nome,
                "created_at": value.created_at,
                "updated_at": value.updated_at,
                "imagem": imagem_de_perfil_do_usuario(value),
            }
        return value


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


class IdentidadePublicaRead(BaseModel):
    """Identidade pública de um Autor: identificador, Nome, e-mail e versão da imagem."""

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
