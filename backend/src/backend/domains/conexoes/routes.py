import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.conexoes.manager import conexao_manager
from backend.domains.conexoes.schemas import ConexaoEstadoRead, ConexoesListRead
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

conexoes_router = APIRouter(prefix="/usuarios", tags=["conexoes"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@conexoes_router.get("/me/conexoes", response_model=ConexoesListRead)
async def list_my_conexoes(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ConexoesListRead:
    """Lista quem eu sigo, quem me segue e colegas de Projeto (conexões naturais)."""
    return await conexao_manager.listar(session, current_user)


@conexoes_router.post("/{user_id}/seguir", response_model=ConexaoEstadoRead)
async def follow_user(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ConexaoEstadoRead:
    """Segue um participante entrega idempotente, sem aprovação."""
    return await conexao_manager.seguir(session, current_user, user_id)


@conexoes_router.delete("/{user_id}/seguir", status_code=status.HTTP_204_NO_CONTENT)
async def unfollow_user(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Deixa de seguir um participante (idempotente)."""
    await conexao_manager.deixar_de_seguir(session, current_user, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@conexoes_router.get("/{user_id}/conexoes", response_model=ConexaoEstadoRead)
async def get_user_conexao_estado(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ConexaoEstadoRead:
    """Mostra o estado do vínculo entre mim e um participante (seguindo, me segue, colegas)."""
    return await conexao_manager.estado_publico(session, current_user, user_id)
