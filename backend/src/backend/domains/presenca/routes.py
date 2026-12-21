from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.presenca.manager import presenca_manager
from backend.domains.presenca.schemas import (
    PresencaAtivoRead,
    PresencaPing,
    PresencaPingRead,
    PresencaRead,
    PresencaUpdate,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

presenca_router = APIRouter(tags=["presenca"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@presenca_router.get("/usuarios/me/presenca", response_model=PresencaRead)
async def get_my_presenca(current_user: CurrentUser) -> PresencaRead:
    """Estado de Presença do próprio usuário (padrão: online)."""
    return await presenca_manager.obter(current_user)


@presenca_router.patch("/usuarios/me/presenca", response_model=PresencaRead)
async def update_my_presenca(
    payload: PresencaUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PresencaRead:
    """Altera o estado de Presença do próprio usuário (online, focado ou invisível)."""
    return await presenca_manager.atualizar(session, current_user, payload.estado)


@presenca_router.post("/usuarios/me/presenca/ping", response_model=PresencaPingRead)
async def ping_my_presenca(
    payload: PresencaPing,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PresencaPingRead:
    """Registra heartbeat de Presença (atividade atual e Projeto, opcionais)."""
    return await presenca_manager.registrar_ping(
        session,
        current_user,
        atividade=payload.atividade,
        projeto_id=payload.projeto_id,
    )


@presenca_router.get("/presenca/ativos", response_model=list[PresencaAtivoRead])
async def list_presenca_ativos(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[PresencaAtivoRead]:
    """Lista Presença ao vivo de Conexões e colegas de Projeto (sem expor e-mail)."""
    return await presenca_manager.listar_ativos(session, current_user)
