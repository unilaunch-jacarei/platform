"""Autorização das operações de catálogo e concessão de conquistas.

Conquistas globais são geridas pelo moderador (superusuário). Conquistas de
projeto podem ser criadas e concedidas pelo owner/admin do quadro, e o
beneficiário precisa participar do projeto.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.badges.models import Badge, BadgeGrantType
from backend.domains.boards.dependencies import get_user_board_role, has_board_role
from backend.domains.boards.models import Board, BoardRole
from backend.domains.usuarios.models import User
from backend.error import ForbiddenError, NotFoundError, UnprocessableEntityError


async def ensure_can_create(session: AsyncSession, user: User, board_id: uuid.UUID | None) -> None:
    if board_id is None:
        if not user.is_superuser:
            raise ForbiddenError("Apenas o moderador pode criar conquistas globais")
        return

    board = await session.scalar(select(Board.id).where(Board.id == board_id))
    if board is None:
        raise NotFoundError("Projeto não encontrado")

    role = await get_user_board_role(session, board_id, user)
    if not has_board_role(role, BoardRole.ADMIN):
        raise ForbiddenError("Você não possui permissão para criar conquistas neste projeto")


async def ensure_can_manage(session: AsyncSession, badge: Badge, user: User) -> None:
    if badge.board_id is None:
        if not user.is_superuser:
            raise ForbiddenError("Apenas o moderador pode gerenciar conquistas globais")
        return

    role = await get_user_board_role(session, badge.board_id, user)
    if not has_board_role(role, BoardRole.ADMIN):
        raise ForbiddenError("Você não possui permissão para gerenciar conquistas deste projeto")


async def ensure_can_award(session: AsyncSession, badge: Badge, user: User, target: User) -> None:
    if badge.grant_type == BadgeGrantType.AUTOMATIC:
        if not user.is_superuser:
            raise ForbiddenError("Conquistas automáticas são concedidas pelo sistema")
        return

    if badge.board_id is None:
        if not user.is_superuser:
            raise ForbiddenError("Apenas o moderador pode conceder conquistas globais")
    else:
        role = await get_user_board_role(session, badge.board_id, user)
        if not has_board_role(role, BoardRole.ADMIN):
            raise ForbiddenError("Você não possui permissão para conceder conquistas neste projeto")
        target_role = await get_user_board_role(session, badge.board_id, target)
        if target_role is None:
            raise UnprocessableEntityError("O usuário precisa ser membro do projeto")

    if not target.is_active:
        raise UnprocessableEntityError("Não é possível conceder conquistas a um usuário inativo")
