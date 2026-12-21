"""Rotas da Contratação: Vagas, Constraints e Candidaturas."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.boards.dependencies import (
    get_user_board_role,
    has_board_role,
    require_board_role,
    require_user_board_role,
)
from backend.domains.boards.models import BoardRole
from backend.domains.boards.schemas import BoardMemberUserRead
from backend.domains.contratacao.manager import contratacao_manager
from backend.domains.contratacao.schemas import (
    CandidatoRead,
    CandidaturaCreate,
    CandidaturaRead,
    ConstraintCreate,
    ConstraintRead,
    ConstraintUpdate,
    VagaCreate,
    VagaRead,
    VagaUpdate,
    VitrineVagaRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.error import ForbiddenError

contratacao_router = APIRouter(prefix="/contratacao", tags=["contratacao"])
vagas_router = APIRouter(prefix="/vagas", tags=["contratacao"])
candidaturas_router = APIRouter(prefix="/candidaturas", tags=["contratacao"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]

_GERENTE_ROLES = [BoardRole.ADMIN, BoardRole.OWNER]
_LEITURA_ROLES = [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
_MEMBER_ROLES = [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]


# --- Vitrine (usuários autenticados) ---


@vagas_router.get("", response_model=list[VitrineVagaRead])
async def list_vitrine_vagas(
    _current_user: CurrentUser,
    session: DatabaseSession,
) -> list[VitrineVagaRead]:
    """Vitrine de Vagas: Projetos em Contratação, acessível a qualquer autenticado."""
    vagas = await contratacao_manager.list_vitrine(session)
    return [contratacao_manager.to_vitrine_read(vaga) for vaga in vagas]


# --- Vagas por Projeto (Gerente) ---


@contratacao_router.get("/boards/{board_id}/vagas", response_model=list[VagaRead])
async def list_board_vagas(
    board_id: uuid.UUID,
    _role: Annotated[BoardRole, Depends(require_board_role(_LEITURA_ROLES))],
    session: DatabaseSession,
) -> list[VagaRead]:
    """Lista as Vagas de um Projeto (membro+ lê, Gerente gerencia)."""
    return await contratacao_manager.list_vagas_by_board(session, board_id)


@contratacao_router.post(
    "/boards/{board_id}/vagas",
    response_model=VagaRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_board_vaga(
    board_id: uuid.UUID,
    data: VagaCreate,
    _role: Annotated[BoardRole, Depends(require_board_role(_GERENTE_ROLES))],
    session: DatabaseSession,
) -> VagaRead:
    """Publica uma Vaga em um Projeto em Contratação."""
    vaga = await contratacao_manager.create_vaga(session, board_id, data)
    return contratacao_manager._to_vaga_read(vaga)


@contratacao_router.patch("/vagas/{vaga_id}", response_model=VagaRead)
async def update_vaga(
    vaga_id: uuid.UUID,
    data: VagaUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> VagaRead:
    """Edita uma Vaga (somente Gerente do Projeto)."""
    board_id = await contratacao_manager.get_vaga_board_id(session, vaga_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    vaga = await contratacao_manager.update_vaga(session, vaga_id, data)
    return contratacao_manager._to_vaga_read(vaga)


@contratacao_router.delete("/vagas/{vaga_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vaga(
    vaga_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Remove uma Vaga (somente Gerente do Projeto)."""
    board_id = await contratacao_manager.get_vaga_board_id(session, vaga_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    await contratacao_manager.delete_vaga(session, vaga_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Constraints (Gerente) ---


@contratacao_router.post(
    "/vagas/{vaga_id}/constraint",
    response_model=ConstraintRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_constraint(
    vaga_id: uuid.UUID,
    data: ConstraintCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ConstraintRead:
    """Associa uma Constraint à Vaga (somente Gerente do Projeto)."""
    board_id = await contratacao_manager.get_vaga_board_id(session, vaga_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    constraint = await contratacao_manager.create_constraint(session, vaga_id, data)
    return ConstraintRead.model_validate(constraint)


@contratacao_router.patch("/constraints/{constraint_id}", response_model=ConstraintRead)
async def update_constraint(
    constraint_id: uuid.UUID,
    data: ConstraintUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ConstraintRead:
    """Edita uma Constraint (somente Gerente do Projeto)."""
    board_id = await contratacao_manager.get_constraint_board_id(session, constraint_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    constraint = await contratacao_manager.update_constraint(session, constraint_id, data)
    return ConstraintRead.model_validate(constraint)


@contratacao_router.delete("/constraints/{constraint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_constraint(
    constraint_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Remove a Constraint de uma Vaga (somente Gerente do Projeto)."""
    board_id = await contratacao_manager.get_constraint_board_id(session, constraint_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    await contratacao_manager.delete_constraint(session, constraint_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Candidaturas (Desenvolvedor) ---


@vagas_router.post(
    "/{vaga_id}/candidaturas",
    response_model=CandidaturaRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_candidatura(
    vaga_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    data: CandidaturaCreate | None = None,
) -> CandidaturaRead:
    """Desenvolvedor se candidata a uma Vaga em Contratação."""
    candidatura = await contratacao_manager.create_candidatura(
        session, vaga_id, current_user, mensagem=data.mensagem if data else None
    )
    return _to_candidatura_read(session, candidatura)


@candidaturas_router.get("", response_model=list[CandidaturaRead])
async def list_my_candidaturas(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[CandidaturaRead]:
    """Lista as próprias Candidaturas do usuário autenticado."""
    candidaturas = await contratacao_manager.list_candidaturas_by_candidato(
        session, current_user.id
    )
    return [_to_candidatura_read(session, item) for item in candidaturas]


@candidaturas_router.delete("/{candidatura_id}", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw_candidatura(
    candidatura_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Desenvolvedor retira a própria Candidatura."""
    await contratacao_manager.withdraw_candidatura(session, candidatura_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Candidaturas (Gerente) ---


@contratacao_router.get("/boards/{board_id}/candidaturas", response_model=list[CandidaturaRead])
async def list_board_candidaturas(
    board_id: uuid.UUID,
    _role: Annotated[BoardRole, Depends(require_board_role(_MEMBER_ROLES))],
    session: DatabaseSession,
) -> list[CandidaturaRead]:
    """Lista as Candidaturas de todas as Vagas de um Projeto (membro+)."""
    candidaturas = await contratacao_manager.list_candidaturas_by_board(session, board_id)
    return [_to_candidatura_read(session, item) for item in candidaturas]


@contratacao_router.get("/boards/{board_id}/candidatos", response_model=list[CandidatoRead])
async def list_board_candidatos(
    board_id: uuid.UUID,
    _role: Annotated[BoardRole, Depends(require_board_role(_MEMBER_ROLES))],
    session: DatabaseSession,
) -> list[CandidatoRead]:
    """Lista os candidatos de um Projeto com o status de cada Candidatura."""
    candidaturas = await contratacao_manager.list_candidaturas_by_board(session, board_id)
    result: list[CandidatoRead] = []
    for item in candidaturas:
        candidato = (
            BoardMemberUserRead.model_validate(item.candidato)
            if item.candidato is not None
            else None
        )
        result.append(
            CandidatoRead(
                candidatura_id=item.id,
                vaga_id=item.vaga_id,
                vaga_titulo=item.vaga.titulo,
                candidato=candidato,
                status=item.status,
                mensagem=item.mensagem,
                criado_em=item.created_at,
            )
        )
    return result


@contratacao_router.get("/vagas/{vaga_id}/candidaturas", response_model=list[CandidaturaRead])
async def list_vaga_candidaturas(
    vaga_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[CandidaturaRead]:
    """Lista as Candidaturas de uma Vaga.

    O Gerente do Projeto (admin/owner) vê todas; um participante membro+ vê as
    Candidaturas do próprio escopo (as suas).
    """
    board_id = await contratacao_manager.get_vaga_board_id(session, vaga_id)
    role = await get_user_board_role(session, board_id, current_user)
    if role is None:
        raise ForbiddenError("Você não é membro deste quadro")
    if has_board_role(role, BoardRole.ADMIN):
        candidaturas = await contratacao_manager.list_candidaturas_by_vaga(session, vaga_id)
    elif has_board_role(role, BoardRole.MEMBER):
        candidaturas = [
            item
            for item in await contratacao_manager.list_candidaturas_by_vaga(session, vaga_id)
            if item.candidato_id == current_user.id
        ]
    else:
        raise ForbiddenError("Você não possui permissão suficiente para esta operação")
    return [_to_candidatura_read(session, item) for item in candidaturas]


@contratacao_router.post(
    "/candidaturas/{candidatura_id}/selecionar",
    response_model=CandidaturaRead,
)
async def select_candidatura(
    candidatura_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CandidaturaRead:
    """Gerente seleciona um candidato: vira ``member`` do Projeto e a Candidatura é marcada."""
    board_id = await contratacao_manager.get_candidatura_board_id(session, candidatura_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    candidatura = await contratacao_manager.select_candidatura(
        session, candidatura_id, current_user.id
    )
    return _to_candidatura_read(session, candidatura)


@contratacao_router.post(
    "/candidaturas/{candidatura_id}/rejeitar",
    response_model=CandidaturaRead,
)
async def reject_candidatura(
    candidatura_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CandidaturaRead:
    """Gerente marca uma Candidatura como rejeitada."""
    board_id = await contratacao_manager.get_candidatura_board_id(session, candidatura_id)
    await require_user_board_role(session, board_id, current_user, _GERENTE_ROLES)
    candidatura = await contratacao_manager.reject_candidatura(session, candidatura_id)
    return _to_candidatura_read(session, candidatura)


def _to_candidatura_read(session: AsyncSession, candidatura) -> CandidaturaRead:
    """Monta ``CandidaturaRead`` reutilizando o candidato já carregado."""
    return CandidaturaRead(
        id=candidatura.id,
        vaga_id=candidatura.vaga_id,
        candidato_id=candidatura.candidato_id,
        mensagem=candidatura.mensagem,
        status=candidatura.status,
        selecionada_por_id=candidatura.selecionada_por_id,
        selecionada_em=candidatura.selecionada_em,
        candidato=(
            BoardMemberUserRead.model_validate(candidatura.candidato)
            if candidatura.candidato is not None
            else None
        ),
        created_at=candidatura.created_at,
        updated_at=candidatura.updated_at,
    )
