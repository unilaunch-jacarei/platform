import uuid
from datetime import datetime

from fastapi_users import schemas
from pydantic import ConfigDict, EmailStr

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
