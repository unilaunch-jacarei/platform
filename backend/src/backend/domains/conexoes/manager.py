"""Regras das Conexões assimétricas (seguir) e colegas de Projeto."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.boards.models import Board, BoardMember
from backend.domains.conexoes.models import Conexao
from backend.domains.conexoes.schemas import (
    ConexaoEstadoRead,
    ConexaoUsuarioRead,
    ConexoesListRead,
)
from backend.domains.usuarios.models import User
from backend.error import NotFoundError, UnprocessableEntityError


class ConexaoManager:
    """Vínculo social assimétrico: seguir/deixar de seguir e colegas de Projeto."""

    async def seguir(
        self, session: AsyncSession, user: User, alvo_id: uuid.UUID
    ) -> ConexaoEstadoRead:
        if alvo_id == user.id:
            raise UnprocessableEntityError("Você não pode seguir a si mesmo")

        alvo = await self._get_user(session, alvo_id)

        existente = await session.scalar(
            select(Conexao).where(
                Conexao.seguidor_id == user.id,
                Conexao.seguido_id == alvo.id,
            )
        )
        if existente is None:
            session.add(Conexao(seguidor_id=user.id, seguido_id=alvo.id))
            try:
                await session.commit()
            except IntegrityError:
                # Seguir é idempotente: outra requisição concorrente já criou o vínculo.
                await session.rollback()
                existente = await session.scalar(
                    select(Conexao).where(
                        Conexao.seguidor_id == user.id,
                        Conexao.seguido_id == alvo.id,
                    )
                )
                if existente is None:
                    raise

        return await self.estado(session, user, alvo)

    async def deixar_de_seguir(self, session: AsyncSession, user: User, alvo_id: uuid.UUID) -> None:
        if alvo_id == user.id:
            raise UnprocessableEntityError("Você não pode deixar de seguir a si mesmo")
        await self._get_user(session, alvo_id)

        await session.execute(
            delete(Conexao).where(
                Conexao.seguidor_id == user.id,
                Conexao.seguido_id == alvo_id,
            )
        )
        await session.commit()

    async def listar(self, session: AsyncSession, user: User) -> ConexoesListRead:
        seguindo = await self._users(
            session,
            select(User)
            .join(Conexao, Conexao.seguido_id == User.id)
            .where(Conexao.seguidor_id == user.id)
            .order_by(Conexao.created_at.asc()),
        )
        seguidores = await self._users(
            session,
            select(User)
            .join(Conexao, Conexao.seguidor_id == User.id)
            .where(Conexao.seguido_id == user.id)
            .order_by(Conexao.created_at.asc()),
        )
        colegas = await self.colegas(session, user.id)
        return ConexoesListRead(
            seguindo=[ConexaoUsuarioRead.model_validate(u) for u in seguindo],
            seguidores=[ConexaoUsuarioRead.model_validate(u) for u in seguidores],
            colegas=[ConexaoUsuarioRead.model_validate(u) for u in colegas],
        )

    async def estado(self, session: AsyncSession, user: User, alvo: User) -> ConexaoEstadoRead:
        seguindo = await self._seguindo(session, user.id, alvo.id)
        me_segue = await self._seguindo(session, alvo.id, user.id)
        colegas = alvo.id in {u.id for u in await self.colegas(session, user.id)}
        return ConexaoEstadoRead(
            usuario=ConexaoUsuarioRead.model_validate(alvo),
            seguindo=seguindo,
            me_segue=me_segue,
            colegas=colegas,
        )

    async def estado_publico(
        self, session: AsyncSession, user: User, alvo_id: uuid.UUID
    ) -> ConexaoEstadoRead:
        alvo = await self._get_user(session, alvo_id)
        return await self.estado(session, user, alvo)

    async def colegas(self, session: AsyncSession, user_id: uuid.UUID) -> list[User]:
        """Participantes que dividem ao menos um Projeto com o usuário."""
        meus_projetos = (
            select(Board.id)
            .join(BoardMember, BoardMember.board_id == Board.id)
            .where((Board.owner_id == user_id) | (BoardMember.user_id == user_id))
        )
        ids = set(
            (
                await session.scalars(
                    select(BoardMember.user_id)
                    .join(Board, Board.id == BoardMember.board_id)
                    .where(
                        BoardMember.board_id.in_(meus_projetos),
                        BoardMember.user_id != user_id,
                    )
                )
            ).all()
        )
        ids |= set(
            (
                await session.scalars(
                    select(Board.owner_id).where(
                        Board.id.in_(meus_projetos), Board.owner_id != user_id
                    )
                )
            ).all()
        )
        if not ids:
            return []
        return list(
            (
                await session.scalars(
                    select(User).where(User.id.in_(ids)).order_by(User.nome.asc(), User.email.asc())
                )
            ).all()
        )

    async def _get_user(self, session: AsyncSession, user_id: uuid.UUID) -> User:
        user = await session.scalar(select(User).where(User.id == user_id))
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user

    async def _seguindo(
        self, session: AsyncSession, seguidor_id: uuid.UUID, seguido_id: uuid.UUID
    ) -> bool:
        return (
            await session.scalar(
                select(Conexao.id).where(
                    Conexao.seguidor_id == seguidor_id,
                    Conexao.seguido_id == seguido_id,
                )
            )
        ) is not None

    async def _users(self, session: AsyncSession, stmt) -> list[User]:
        return list((await session.scalars(stmt)).all())


conexao_manager = ConexaoManager()
