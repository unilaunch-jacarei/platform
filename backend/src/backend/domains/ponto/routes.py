import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.ponto.manager import time_entry_manager
from backend.domains.ponto.schemas import (
    BoardPontoTimeRead,
    StartTimeEntryRequest,
    TimeEntryListRead,
    TimeEntryRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

ponto_router = APIRouter(prefix="/ponto", tags=["ponto"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@ponto_router.get("/ativo", response_model=TimeEntryRead | None)
async def get_active_time_entry(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> TimeEntryRead | None:
    """Retorna o registro de ponto em aberto, se existir."""
    return await time_entry_manager.active(session, current_user)


@ponto_router.post(
    "/iniciar",
    response_model=TimeEntryRead,
    status_code=status.HTTP_201_CREATED,
)
async def start_time_entry(
    data: StartTimeEntryRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> TimeEntryRead:
    """Abre um registro de ponto no projeto informado."""
    return await time_entry_manager.start(session, current_user, data.board_id)


@ponto_router.post("/encerrar", response_model=TimeEntryRead)
async def close_active_time_entry(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> TimeEntryRead:
    """Encerra o registro de ponto em aberto e calcula a duração."""
    return await time_entry_manager.close_active(session, current_user)


@ponto_router.post("/registros/{entry_id}/encerrar", response_model=TimeEntryRead)
async def close_time_entry(
    entry_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> TimeEntryRead:
    """Encerra um registro de ponto específico do usuário."""
    return await time_entry_manager.close(session, current_user, entry_id)


@ponto_router.get("/registros", response_model=TimeEntryListRead)
async def list_time_entries(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> TimeEntryListRead:
    """Lista os registros de ponto do usuário, do mais recente para o mais antigo."""
    return await time_entry_manager.history(session, current_user, limit)


@ponto_router.get("/boards/{board_id}/ponto-time", response_model=BoardPontoTimeRead)
async def get_board_ponto_time(
    board_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> BoardPontoTimeRead:
    """Tempo do Ponto do Projeto (Métricas: fonte "ponto", separada do Companion).

    Alimenta o número "Fonte: Ponto" das Métricas sem somar o tempo do
    Companion (ADR 0001). Qualquer Membro do Projeto (viewer ou acima) lê.
    """
    return await time_entry_manager.board_ponto_time(session, current_user, board_id)
