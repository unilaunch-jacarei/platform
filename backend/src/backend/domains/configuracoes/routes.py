from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.domains.configuracoes.manager import Preferencias, preferencias_manager
from backend.domains.configuracoes.schemas import (
    PreferenciasRead,
    PreferenciasUpdate,
    SenhaAlterada,
    SenhaUpdate,
)
from backend.domains.configuracoes.senha import senha_manager
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.manager import UserManager, get_user_manager
from backend.domains.usuarios.models import User
from backend.infra.limiter import get_user_or_client_address, limiter

configuracoes_router = APIRouter(prefix="/usuarios/me", tags=["configuracoes"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]
UserManagerDep = Annotated[UserManager, Depends(get_user_manager)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@configuracoes_router.get("/preferencias", response_model=PreferenciasRead)
async def read_own_preferences(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PreferenciasRead:
    """Devolve as preferências da conta, aplicando os padrões quando nunca houve escrita."""
    return PreferenciasRead.model_validate(await preferencias_manager.ler(session, current_user.id))


@configuracoes_router.put("/preferencias", response_model=PreferenciasRead)
async def replace_own_preferences(
    payload: PreferenciasUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PreferenciasRead:
    """Substitui a linha inteira de preferências; repetir a escrita é idempotente."""
    salvas = await preferencias_manager.salvar(
        session, current_user.id, Preferencias(**payload.model_dump())
    )
    return PreferenciasRead.model_validate(salvas)


@configuracoes_router.put("/senha", response_model=SenhaAlterada)
@limiter.limit("5/minute", key_func=get_user_or_client_address)
async def change_own_password(
    request: Request,
    payload: SenhaUpdate,
    current_user: CurrentUser,
    user_manager: UserManagerDep,
    settings: SettingsDep,
) -> SenhaAlterada:
    """Troca a senha com a atual e mantém permissões e tokens já emitidos."""
    await senha_manager.alterar(user_manager, current_user, payload)
    return SenhaAlterada(
        mensagem="Senha alterada. Outras sessões seguem válidas até o token expirar.",
        outras_sessoes_validas=True,
        validade_do_token_segundos=settings.jwt_lifetime_seconds,
    )
