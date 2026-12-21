from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.presenca.manager import presenca_manager
from backend.domains.presenca.schemas import PresencaRead, PresencaUpdate
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

presenca_router = APIRouter(prefix="/usuarios/me", tags=["presenca"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@presenca_router.get("/presenca", response_model=PresencaRead)
async def get_my_presenca(current_user: CurrentUser) -> PresencaRead:
    """Estado de Presença do próprio usuário (padrão: online)."""
    return await presenca_manager.obter(current_user)


@presenca_router.patch("/presenca", response_model=PresencaRead)
async def update_my_presenca(
    payload: PresencaUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PresencaRead:
    """Altera o estado de Presença do próprio usuário (online, focado ou invisível)."""
    return await presenca_manager.atualizar(session, current_user, payload.estado)
