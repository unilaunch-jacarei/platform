import uuid
from datetime import datetime

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, EmailStr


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
