import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.notificacoes.manager import notificacao_manager
from backend.domains.notificacoes.schemas import (
    NotificacaoContagemRead,
    NotificacaoMarcadasRead,
    NotificacaoPage,
    NotificacaoRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

notificacoes_router = APIRouter(prefix="/notificacoes", tags=["notificacoes"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@notificacoes_router.get("", response_model=NotificacaoPage)
async def list_notificacoes(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> NotificacaoPage:
    """Lista as notificações visíveis do usuário autenticado por cursor."""
    return await notificacao_manager.list(session, current_user, limit=limit, cursor=cursor)


@notificacoes_router.get("/contagem", response_model=NotificacaoContagemRead)
async def count_unread_notificacoes(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> NotificacaoContagemRead:
    """Devolve o total de notificações não lidas visíveis ao usuário."""
    return NotificacaoContagemRead(
        unread=await notificacao_manager.unread_count(session, current_user)
    )


@notificacoes_router.post("/lidas", response_model=NotificacaoMarcadasRead)
async def mark_all_notificacoes_read(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> NotificacaoMarcadasRead:
    """Marca como lidas todas as notificações não lidas do usuário."""
    return NotificacaoMarcadasRead(
        marcadas=await notificacao_manager.mark_all_read(session, current_user)
    )


@notificacoes_router.patch("/{notificacao_id}/lida", response_model=NotificacaoRead)
async def mark_notificacao_read(
    notificacao_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> NotificacaoRead:
    """Marca uma notificação do próprio destinatário como lida."""
    return await notificacao_manager.mark_read(session, current_user, notificacao_id)
