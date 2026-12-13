import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.usuarios.auth import (
    auth_backend,
    current_active_user,
    current_superuser,
    fastapi_users,
)
from backend.domains.usuarios.manager import UserManager, get_user_manager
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
Superuser = Annotated[User, Depends(current_superuser)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]
UserManagerDep = Annotated[UserManager, Depends(get_user_manager)]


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


@users_router.get("/me", response_model=UserRead)
async def read_current_user(current_user: CurrentUser) -> UserRead:
    """Devolve a conta do usuário autenticado."""
    return UserRead.model_validate(current_user)


@users_router.patch("/me", response_model=UserRead)
async def update_current_user(
    payload: PerfilUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> UserRead:
    """Atualiza os dados do Perfil; e-mail e senha têm rotas próprias."""
    await perfil_manager.update(
        session, current_user, PerfilUpdate(**payload.model_dump(exclude_unset=True))
    )
    return UserRead.model_validate(current_user)


async def _user_or_404(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
    return user


@users_router.get("/{user_id}", response_model=UserRead)
async def read_user(
    user_id: uuid.UUID,
    _current_user: Superuser,
    session: DatabaseSession,
) -> UserRead:
    """Devolve outra conta, restrito a superusuário."""
    return UserRead.model_validate(await _user_or_404(session, user_id))


@users_router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    _current_user: Superuser,
    session: DatabaseSession,
    user_manager: UserManagerDep,
) -> UserRead:
    """Edita outra conta, restrito a superusuário, com o schema completo da conta."""
    user = await _user_or_404(session, user_id)
    updated = await user_manager.update(payload, user, safe=False)
    return UserRead.model_validate(updated)


@users_router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    _current_user: Superuser,
    session: DatabaseSession,
    user_manager: UserManagerDep,
) -> Response:
    """Remove outra conta, restrito a superusuário."""
    user = await _user_or_404(session, user_id)
    await user_manager.delete(user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
