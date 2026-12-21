import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.loja.manager import loja_manager
from backend.domains.loja.schemas import (
    CategoriaCosmetico,
    CompraCosmeticoResponse,
    EquipamentosRead,
    EquiparCosmeticoRequest,
    LojaCatalogoRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

loja_router = APIRouter(prefix="/loja", tags=["loja"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@loja_router.get("/cosmeticos", response_model=LojaCatalogoRead)
async def list_cosmeticos(
    current_user: CurrentUser,
    session: DatabaseSession,
    categoria: CategoriaCosmetico | None = Query(default=None),
) -> LojaCatalogoRead:
    """Lista o catálogo da Loja com o saldo atual e estado owned/equipped."""
    return await loja_manager.list_catalog(session, current_user.id, categoria=categoria)


@loja_router.get("/equipamentos/{user_id}", response_model=EquipamentosRead)
async def get_equipamentos(
    user_id: uuid.UUID,
    _current_user: CurrentUser,
    session: DatabaseSession,
) -> EquipamentosRead:
    """Retorna os Cosméticos equipados por categoria para um participante."""
    equipped = await loja_manager.get_equipped_map(session, user_id)
    return EquipamentosRead(**equipped)


@loja_router.post("/cosmeticos/{cosmetico_id}/comprar", response_model=CompraCosmeticoResponse)
async def comprar_cosmetico(
    cosmetico_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CompraCosmeticoResponse:
    """Compra um Cosmético de forma atômica e idempotente usando Créditos."""
    return await loja_manager.comprar_cosmetico(
        session,
        user_id=current_user.id,
        cosmetico_id=cosmetico_id,
    )


@loja_router.put("/equipamentos/{categoria}", response_model=EquipamentosRead)
async def equipar_cosmetico(
    categoria: CategoriaCosmetico,
    payload: EquiparCosmeticoRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> EquipamentosRead:
    """Equipa ou desequipa (cosmetico_id=null) um Cosmético no slot da categoria."""
    return await loja_manager.equipar_cosmetico(
        session,
        user_id=current_user.id,
        categoria=categoria,
        cosmetico_id=payload.cosmetico_id,
    )
