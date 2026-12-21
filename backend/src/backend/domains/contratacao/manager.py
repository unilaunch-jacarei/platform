"""Regras de negócio da Contratação: Vagas, Constraints e Candidaturas."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.boards.models import Board, BoardMember, BoardRole, EstadoProjeto
from backend.domains.contratacao.models import (
    Candidatura,
    CandidaturaStatus,
    Constraint,
    Vaga,
)
from backend.domains.contratacao.schemas import (
    ConstraintCreate,
    ConstraintRead,
    ConstraintUpdate,
    VagaCreate,
    VagaRead,
    VagaUpdate,
    VitrineVagaBoardRead,
    VitrineVagaRead,
)
from backend.domains.usuarios.models import PapelConta, User
from backend.error import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)

_ESTADOS_QUE_ACEITAM_CANDIDATURA = {EstadoProjeto.CONTRATANDO}


class ContratacaoManager:
    """Gerencia Vagas, Constraints e Candidaturas de um Projeto.

    Todas as leituras devolvem objetos já carregados (``constraint`` e
    ``candidaturas``), evitando lazy loading em contexto assíncrono.
    """

    # --- Helpers de leitura ---

    def _vaga_query(self):
        return (
            select(Vaga)
            .options(
                selectinload(Vaga.constraint),
                selectinload(Vaga.candidaturas),
            )
            .execution_options(populate_existing=True)
        )

    async def _get_vaga(self, session: AsyncSession, vaga_id: uuid.UUID) -> Vaga:
        vaga = await session.scalar(self._vaga_query().where(Vaga.id == vaga_id))
        if vaga is None:
            raise NotFoundError("Vaga não encontrada")
        return vaga

    async def _get_candidatura(
        self, session: AsyncSession, candidatura_id: uuid.UUID
    ) -> Candidatura:
        candidatura = await session.scalar(
            select(Candidatura)
            .where(Candidatura.id == candidatura_id)
            .options(selectinload(Candidatura.candidato))
            .execution_options(populate_existing=True)
        )
        if candidatura is None:
            raise NotFoundError("Candidatura não encontrada")
        return candidatura

    async def get_vaga(self, session: AsyncSession, vaga_id: uuid.UUID) -> Vaga:
        return await self._get_vaga(session, vaga_id)

    async def get_vaga_board_id(self, session: AsyncSession, vaga_id: uuid.UUID) -> uuid.UUID:
        board_id = await session.scalar(select(Vaga.board_id).where(Vaga.id == vaga_id))
        if board_id is None:
            raise NotFoundError("Vaga não encontrada")
        return board_id

    async def get_constraint_board_id(
        self, session: AsyncSession, constraint_id: uuid.UUID
    ) -> uuid.UUID:
        board_id = await session.scalar(
            select(Vaga.board_id)
            .join(Constraint, Constraint.vaga_id == Vaga.id)
            .where(Constraint.id == constraint_id)
        )
        if board_id is None:
            raise NotFoundError("Constraint não encontrada")
        return board_id

    async def get_candidatura_board_id(
        self, session: AsyncSession, candidatura_id: uuid.UUID
    ) -> uuid.UUID:
        board_id = await session.scalar(
            select(Vaga.board_id)
            .join(Candidatura, Candidatura.vaga_id == Vaga.id)
            .where(Candidatura.id == candidatura_id)
        )
        if board_id is None:
            raise NotFoundError("Candidatura não encontrada")
        return board_id

    # --- Vagas (Gerente) ---

    async def list_vagas_by_board(
        self, session: AsyncSession, board_id: uuid.UUID
    ) -> list[VagaRead]:
        """Lista as Vagas de um Projeto (para o Gerente montar a Contratação)."""
        result = await session.scalars(
            self._vaga_query().where(Vaga.board_id == board_id).order_by(Vaga.created_at.asc())
        )
        return [self._to_vaga_read(vaga) for vaga in result.all()]

    async def list_vitrine(self, session: AsyncSession) -> list[Vaga]:
        """Vitrine de Vagas: apenas Projetos em Contratação, com constraint e Projeto."""
        stmt = (
            select(Vaga)
            .join(Board, Board.id == Vaga.board_id)
            .where(Board.estado == EstadoProjeto.CONTRATANDO)
            .options(
                selectinload(Vaga.constraint),
                selectinload(Vaga.candidaturas),
                selectinload(Vaga.board),
            )
            .execution_options(populate_existing=True)
            .order_by(Vaga.created_at.desc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def _require_projeto_em_contratacao(
        self, session: AsyncSession, board_id: uuid.UUID
    ) -> Board:
        """Exige um Projeto em Contratação: Vagas e Candidaturas só avançam nessa fase."""
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Board não encontrado")
        if board.estado != EstadoProjeto.CONTRATANDO:
            raise BadRequestError(
                "Só é possível gerenciar Vagas e Candidaturas em um Projeto que está em Contratação"
            )
        return board

    async def create_vaga(
        self, session: AsyncSession, board_id: uuid.UUID, data: VagaCreate
    ) -> Vaga:
        await self._require_projeto_em_contratacao(session, board_id)

        vaga = Vaga(
            board_id=board_id,
            titulo=data.titulo,
            descricao=data.descricao,
            quantidade_pessoas=data.quantidade_pessoas,
            pagamento_por_hora=data.pagamento_por_hora,
            desafio=data.desafio,
            prazo_dias=data.prazo_dias,
        )
        session.add(vaga)
        await session.flush()

        if data.constraint is not None:
            session.add(Constraint(vaga_id=vaga.id, **data.constraint.model_dump()))

        await session.commit()
        return await self._get_vaga(session, vaga.id)

    async def update_vaga(
        self, session: AsyncSession, vaga_id: uuid.UUID, data: VagaUpdate
    ) -> Vaga:
        vaga = await self._get_vaga(session, vaga_id)
        await self._require_projeto_em_contratacao(session, vaga.board_id)
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(vaga, key, value)
        await session.commit()
        return await self._get_vaga(session, vaga.id)

    async def delete_vaga(self, session: AsyncSession, vaga_id: uuid.UUID) -> None:
        vaga = await self._get_vaga(session, vaga_id)
        await session.delete(vaga)
        await session.commit()

    # --- Constraint da Vaga (1:1) ---

    async def create_constraint(
        self, session: AsyncSession, vaga_id: uuid.UUID, data: ConstraintCreate
    ) -> Constraint:
        vaga = await self._get_vaga(session, vaga_id)
        if vaga.constraint is not None:
            raise ConflictError("Vaga já possui uma Constraint")
        constraint = Constraint(vaga_id=vaga.id, **data.model_dump())
        session.add(constraint)
        await session.commit()
        await session.refresh(constraint)
        return constraint

    async def update_constraint(
        self, session: AsyncSession, constraint_id: uuid.UUID, data: ConstraintUpdate
    ) -> Constraint:
        constraint = await session.scalar(select(Constraint).where(Constraint.id == constraint_id))
        if constraint is None:
            raise NotFoundError("Constraint não encontrada")
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(constraint, key, value)
        await session.commit()
        await session.refresh(constraint)
        return constraint

    async def delete_constraint(self, session: AsyncSession, constraint_id: uuid.UUID) -> None:
        constraint = await session.scalar(select(Constraint).where(Constraint.id == constraint_id))
        if constraint is None:
            raise NotFoundError("Constraint não encontrada")
        await session.delete(constraint)
        await session.commit()

    # --- Candidaturas (Desenvolvedor) ---

    async def create_candidatura(
        self,
        session: AsyncSession,
        vaga_id: uuid.UUID,
        candidato: User,
        mensagem: str | None = None,
    ) -> Candidatura:
        vaga = await self._get_vaga(session, vaga_id)
        board = await session.scalar(select(Board).where(Board.id == vaga.board_id))
        if board is None:
            raise NotFoundError("Board não encontrado")
        if board.estado not in _ESTADOS_QUE_ACEITAM_CANDIDATURA:
            raise ForbiddenError("Este Projeto não está em Contratação")
        if candidato.papel_conta != PapelConta.DESENVOLVEDOR:
            raise ForbiddenError("Apenas Desenvolvedores podem se candidatar a Vagas")

        existente = await session.scalar(
            select(Candidatura).where(
                Candidatura.vaga_id == vaga_id,
                Candidatura.candidato_id == candidato.id,
            )
        )
        if existente is not None:
            raise ConflictError("Você já se candidatou a esta Vaga")

        candidatura = Candidatura(
            vaga_id=vaga_id,
            candidato_id=candidato.id,
            mensagem=mensagem,
            status=CandidaturaStatus.PENDENTE,
        )
        session.add(candidatura)
        await session.commit()
        return await self._get_candidatura(session, candidatura.id)

    async def withdraw_candidatura(
        self, session: AsyncSession, candidatura_id: uuid.UUID, candidato_id: uuid.UUID
    ) -> None:
        candidatura = await self._get_candidatura(session, candidatura_id)
        if candidatura.candidato_id != candidato_id:
            raise ForbiddenError("Você só pode retirar a sua própria Candidatura")
        if candidatura.status == CandidaturaStatus.SELECIONADA:
            raise ConflictError("Candidatura já selecionada não pode ser retirada")
        await session.delete(candidatura)
        await session.commit()

    # --- Candidaturas (Gerente) ---

    async def list_candidaturas_by_board(
        self, session: AsyncSession, board_id: uuid.UUID
    ) -> list[Candidatura]:
        stmt = (
            select(Candidatura)
            .join(Vaga, Vaga.id == Candidatura.vaga_id)
            .where(Vaga.board_id == board_id)
            .options(selectinload(Candidatura.candidato), selectinload(Candidatura.vaga))
            .execution_options(populate_existing=True)
            .order_by(Candidatura.created_at.asc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def list_candidaturas_by_vaga(
        self, session: AsyncSession, vaga_id: uuid.UUID
    ) -> list[Candidatura]:
        stmt = (
            select(Candidatura)
            .where(Candidatura.vaga_id == vaga_id)
            .options(selectinload(Candidatura.candidato), selectinload(Candidatura.vaga))
            .execution_options(populate_existing=True)
            .order_by(Candidatura.created_at.asc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def list_candidaturas_by_candidato(
        self, session: AsyncSession, candidato_id: uuid.UUID
    ) -> list[Candidatura]:
        stmt = (
            select(Candidatura)
            .where(Candidatura.candidato_id == candidato_id)
            .options(selectinload(Candidatura.candidato))
            .execution_options(populate_existing=True)
            .order_by(Candidatura.created_at.desc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def select_candidatura(
        self, session: AsyncSession, candidatura_id: uuid.UUID, selecionador_id: uuid.UUID
    ) -> Candidatura:
        """Seleciona uma Candidatura: vincula o candidato ao Projeto como ``member``
        e marca a Candidatura como ``selecionada``.
        """
        candidatura = await self._get_candidatura(session, candidatura_id)
        vaga = await self._get_vaga(session, candidatura.vaga_id)
        board = await self._require_projeto_em_contratacao(session, vaga.board_id)

        existente = await session.scalar(
            select(BoardMember).where(
                BoardMember.board_id == board.id,
                BoardMember.user_id == candidatura.candidato_id,
            )
        )
        if existente is None:
            session.add(
                BoardMember(
                    board_id=board.id,
                    user_id=candidatura.candidato_id,
                    role=BoardRole.MEMBER,
                )
            )
        candidatura.status = CandidaturaStatus.SELECIONADA
        candidatura.selecionada_por_id = selecionador_id
        candidatura.selecionada_em = datetime.now(UTC)

        await session.commit()
        return await self._get_candidatura(session, candidatura.id)

    async def reject_candidatura(
        self, session: AsyncSession, candidatura_id: uuid.UUID
    ) -> Candidatura:
        candidatura = await self._get_candidatura(session, candidatura_id)
        if candidatura.status == CandidaturaStatus.SELECIONADA:
            raise ConflictError("Candidatura já selecionada não pode ser rejeitada")
        candidatura.status = CandidaturaStatus.REJEITADA
        await session.commit()
        return await self._get_candidatura(session, candidatura.id)

    # --- Projeção (serialização sem lazy load) ---

    def _to_vaga_read(self, vaga: Vaga) -> VagaRead:
        return VagaRead(
            id=vaga.id,
            board_id=vaga.board_id,
            titulo=vaga.titulo,
            descricao=vaga.descricao,
            quantidade_pessoas=vaga.quantidade_pessoas,
            pagamento_por_hora=vaga.pagamento_por_hora,
            desafio=vaga.desafio,
            prazo_dias=vaga.prazo_dias,
            constraint=(
                ConstraintRead.model_validate(vaga.constraint)
                if vaga.constraint is not None
                else None
            ),
            candidaturas_count=len(vaga.candidaturas),
            created_at=vaga.created_at,
            updated_at=vaga.updated_at,
        )

    def to_vitrine_read(self, vaga: Vaga) -> VitrineVagaRead:
        """Projeção da Vitrine: a Vaga + o resumo do Projeto."""
        return VitrineVagaRead(
            id=vaga.id,
            board_id=vaga.board_id,
            titulo=vaga.titulo,
            descricao=vaga.descricao,
            quantidade_pessoas=vaga.quantidade_pessoas,
            pagamento_por_hora=vaga.pagamento_por_hora,
            desafio=vaga.desafio,
            prazo_dias=vaga.prazo_dias,
            constraint=(
                ConstraintRead.model_validate(vaga.constraint)
                if vaga.constraint is not None
                else None
            ),
            board=VitrineVagaBoardRead.model_validate(vaga.board),
            candidaturas_count=len(vaga.candidaturas),
            created_at=vaga.created_at,
            updated_at=vaga.updated_at,
        )


contratacao_manager = ContratacaoManager()
