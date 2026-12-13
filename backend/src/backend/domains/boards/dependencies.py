import uuid
from typing import Annotated, Callable, Coroutine, Sequence

from fastapi import Depends, HTTPException, Path, status
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.boards.models import Board, BoardColumn, BoardMember, BoardRole, Task
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.error import NotFoundError, UnprocessableEntityError

ROLE_HIERARCHY: dict[BoardRole, int] = {
    BoardRole.VIEWER: 1,
    BoardRole.MEMBER: 2,
    BoardRole.ADMIN: 3,
    BoardRole.OWNER: 4,
}


def has_board_role(user_role: BoardRole | None, minimum_role: BoardRole) -> bool:
    return user_role is not None and ROLE_HIERARCHY[user_role] >= ROLE_HIERARCHY[minimum_role]


def accessible_board_ids(user: User) -> Select:
    """Subquery dos quadros em que o usuário é dono ou membro."""
    return (
        select(BoardMember.board_id)
        .where(BoardMember.user_id == user.id)
        .union(select(Board.id).where(Board.owner_id == user.id))
    )


def visible_board_ids(user: User) -> Select:
    """Subquery dos quadros visíveis: todos para superusuário, os acessíveis para os demais."""
    if user.is_superuser:
        return select(Board.id)
    return accessible_board_ids(user)


async def can_view_board(session: AsyncSession, user: User, board_id: uuid.UUID) -> bool:
    """Indica se o quadro existe e está visível, sem revelar qual condição falhou."""
    return (
        await session.scalar(
            select(Board.id).where(Board.id == board_id, Board.id.in_(visible_board_ids(user)))
        )
    ) is not None


async def get_user_board_role(
    session: AsyncSession,
    board_id: uuid.UUID,
    user: User,
) -> BoardRole | None:
    """Busca o papel (role) do usuário no quadro.

    Superusuários e o dono direto do board assumem 'owner' automaticamente.
    """
    if user.is_superuser:
        return BoardRole.OWNER

    # 1. Verifica se o usuário é o criador/dono direto do Board
    stmt_board = select(Board.owner_id).where(Board.id == board_id)
    board_owner_id = (await session.execute(stmt_board)).scalar_one_or_none()

    if board_owner_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Board não encontrado",
        )

    if board_owner_id == user.id:
        return BoardRole.OWNER

    # 2. Busca o vínculo na tabela de membros
    stmt_member = select(BoardMember.role).where(
        BoardMember.board_id == board_id,
        BoardMember.user_id == user.id,
    )
    role_str = (await session.execute(stmt_member)).scalar_one_or_none()

    if role_str is None:
        return None

    return BoardRole(role_str)


async def get_user_board_role_for_board(
    session: AsyncSession,
    board: Board,
    user: User,
) -> BoardRole | None:
    """Papel do usuário em um quadro já carregado, sem reler o dono."""
    if user.is_superuser or board.owner_id == user.id:
        return BoardRole.OWNER

    role_str = await session.scalar(
        select(BoardMember.role).where(
            BoardMember.board_id == board.id,
            BoardMember.user_id == user.id,
        )
    )
    if role_str is None:
        return None
    return BoardRole(role_str)


def _ensure_allowed_role(
    user_role: BoardRole | None, allowed_roles: Sequence[BoardRole]
) -> BoardRole:
    """Valida se o papel do usuário satisfaz alguma das permissões exigidas."""
    if user_role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não é membro deste quadro",
        )

    minimum_role = min(allowed_roles, key=ROLE_HIERARCHY.__getitem__)
    if not has_board_role(user_role, minimum_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não possui permissão suficiente para esta operação",
        )

    return user_role


async def require_user_board_role(
    session: AsyncSession,
    board_id: uuid.UUID,
    current_user: User,
    allowed_roles: Sequence[BoardRole],
) -> BoardRole:
    """Valida a permissão do usuário para uma operação em um quadro."""
    user_role = await get_user_board_role(session, board_id, current_user)
    return _ensure_allowed_role(user_role, allowed_roles)


async def ensure_assignable_user(
    session: AsyncSession, board_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    """Garante que o responsável por uma tarefa já participa do quadro."""
    owner_id = await session.scalar(select(Board.owner_id).where(Board.id == board_id))
    if owner_id == user_id:
        return

    member_role = await session.scalar(
        select(BoardMember.role).where(
            BoardMember.board_id == board_id,
            BoardMember.user_id == user_id,
        )
    )
    if member_role is None:
        raise UnprocessableEntityError("O responsável precisa ser membro do quadro")
    if not has_board_role(BoardRole(member_role), BoardRole.MEMBER):
        raise UnprocessableEntityError("O responsável precisa ter permissão de trabalho no quadro")


async def get_column_board_id(session: AsyncSession, column_id: uuid.UUID) -> uuid.UUID:
    """Obtém o quadro de uma coluna, preservando o erro de recurso inexistente."""
    board_id = await session.scalar(select(BoardColumn.board_id).where(BoardColumn.id == column_id))
    if board_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coluna não encontrada",
        )
    return board_id


async def get_task_board_id(session: AsyncSession, task_id: uuid.UUID) -> uuid.UUID:
    """Obtém o quadro de uma tarefa a partir da sua coluna."""
    board_id = await session.scalar(
        select(BoardColumn.board_id)
        .join(Task, Task.column_id == BoardColumn.id)
        .where(Task.id == task_id)
    )
    if board_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tarefa não encontrada",
        )
    return board_id


async def require_task_board_role(
    session: AsyncSession,
    task_id: uuid.UUID,
    current_user: User,
    allowed_roles: Sequence[BoardRole],
) -> BoardRole:
    """Papel no Quadro da Tarefa; sem acesso ao Quadro, a Tarefa não existe."""
    board_id = await get_task_board_id(session, task_id)
    user_role = await get_user_board_role(session, board_id, current_user)
    if user_role is None:
        raise NotFoundError("Tarefa não encontrada")
    return _ensure_allowed_role(user_role, allowed_roles)


def require_board_role(
    allowed_roles: Sequence[BoardRole],
) -> Callable[..., Coroutine[None, None, BoardRole]]:
    """Dependency Factory que valida se o usuário autenticado possui ao menos um

    dos papéis/roles permitidos no Board identificado na URL ({board_id}).
    """

    async def dependency(
        board_id: Annotated[uuid.UUID, Path()],
        current_user: Annotated[User, Depends(current_active_user)],
        session: Annotated[AsyncSession, Depends(get_db)],
    ) -> BoardRole:
        user_role = await get_user_board_role(session, board_id, current_user)
        return _ensure_allowed_role(user_role, allowed_roles)

    return dependency
