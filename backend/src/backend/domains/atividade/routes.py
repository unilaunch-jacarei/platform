from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.atividade.manager import activity_manager
from backend.domains.atividade.schemas import ActivityFeedRead
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

atividade_router = APIRouter(prefix="/atividade", tags=["atividade"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@atividade_router.get("", response_model=ActivityFeedRead)
async def get_activity_feed(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ActivityFeedRead:
    """Feed de Atividade: sinais reais dos Projetos do participante.

    Agrega entregas e movimentações de Tarefas, Ponto e tempo do Companion,
    com a fonte rotulada e sem somar Ponto e Companion (ADR 0001).
    """
    return await activity_manager.feed(session, current_user, limit)
