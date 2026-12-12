from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.usuarios.auth import auth_backend, current_active_user, fastapi_users
from backend.domains.usuarios.models import User
from backend.domains.usuarios.perfil import perfil_manager
from backend.domains.usuarios.schemas import (
    PerfilRead,
    PerfilUpdate,
    UserCreate,
    UserRead,
    UserUpdate,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/usuarios", tags=["usuarios"])
perfil_router = APIRouter(prefix="/usuarios/me", tags=["perfil"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@perfil_router.get("/perfil", response_model=PerfilRead)
async def read_own_profile(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PerfilRead:
    """Devolve o Perfil do usuário autenticado."""
    return await perfil_manager.read(session, current_user)


@perfil_router.patch("/perfil", response_model=PerfilRead)
async def update_own_profile(
    payload: PerfilUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PerfilRead:
    """Atualiza apenas nome, curso, semestre e bio do usuário autenticado."""
    return await perfil_manager.update(session, current_user, payload)


# Rotas de Autenticação JWT (/api/v1/auth/jwt/login, /api/v1/auth/jwt/logout)
auth_router.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/jwt",
)

# Rota de Cadastro (/api/v1/auth/register)
auth_router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
)

# Rotas de Redefinição de Senha (/api/v1/auth/forgot-password, /api/v1/auth/reset-password)
auth_router.include_router(
    fastapi_users.get_reset_password_router(),
)

# Rotas de Verificação de E-mail (/api/v1/auth/request-verify-token, /api/v1/auth/verify)
auth_router.include_router(
    fastapi_users.get_verify_router(UserRead),
)

# Rotas de Usuários (/api/v1/usuarios/me, /api/v1/usuarios/{id})
users_router.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
)
