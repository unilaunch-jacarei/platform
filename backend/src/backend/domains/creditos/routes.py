from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.creditos.manager import creditos_manager
from backend.domains.creditos.schemas import CreditExtratoRead, CreditSaldoRead
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

creditos_router = APIRouter(prefix="/creditos", tags=["creditos"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@creditos_router.get("/saldo", response_model=CreditSaldoRead)
async def get_saldo(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CreditSaldoRead:
    """Retorna o saldo atual de Créditos do participante autenticado."""
    saldo = await creditos_manager.get_balance(session, current_user.id)
    return CreditSaldoRead(saldo=saldo)


@creditos_router.get("/extrato", response_model=CreditExtratoRead)
async def get_extrato(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=50, ge=1, le=200),
) -> CreditExtratoRead:
    """Retorna o saldo e os lançamentos recentes de Créditos do participante autenticado."""
    return await creditos_manager.list_extrato(session, current_user.id, limit=limit)
