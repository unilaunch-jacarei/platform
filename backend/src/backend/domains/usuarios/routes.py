import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.usuarios.auth import auth_backend, current_active_user, fastapi_users
from backend.domains.usuarios.models import User
from backend.domains.usuarios.schemas import (
    HoverCardRead,
    PerfilPublicoRead,
    UserCreate,
    UserRead,
    UserUpdate,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/usuarios", tags=["usuarios"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]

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


@users_router.get("/{user_id}/perfil", response_model=PerfilPublicoRead)
async def get_user_perfil(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PerfilPublicoRead:
    """Currículo Vivo público autenticado — nunca inclui e-mail."""
    from backend.domains.usuarios.perfil import get_perfil_publico

    return await get_perfil_publico(session, current_user, user_id, limit_atividade=limit)


@users_router.get("/{user_id}/hover-card", response_model=HoverCardRead)
async def get_user_hover_card(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> HoverCardRead:
    """Card de Perfil leve — sem e-mail e com Presença respeitando o modo Invisível."""
    from backend.domains.usuarios.perfil import get_hover_card

    return await get_hover_card(session, current_user, user_id)


# Rotas de Usuários (/api/v1/usuarios/me, /api/v1/usuarios/{id})
users_router.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
)
