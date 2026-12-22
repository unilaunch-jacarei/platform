from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.creditos.models import CreditLedgerEntry
from backend.domains.creditos.schemas import CreditExtratoRead, CreditLedgerEntryRead
from backend.error import BadRequestError, ConflictError

BADGE_AWARD_SOURCE_TYPE = "badge_award"


class CreditosManager:
    """Livro-razão (ledger) imutável e idempotente de Créditos."""

    async def get_balance(self, session: AsyncSession, user_id: uuid.UUID) -> int:
        total = await session.scalar(
            select(func.coalesce(func.sum(CreditLedgerEntry.delta), 0)).where(
                CreditLedgerEntry.user_id == user_id
            )
        )
        return int(total or 0)

    async def _get_by_source(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        source_type: str,
        source_id: str,
    ) -> CreditLedgerEntry | None:
        return await session.scalar(
            select(CreditLedgerEntry).where(
                CreditLedgerEntry.user_id == user_id,
                CreditLedgerEntry.source_type == source_type,
                CreditLedgerEntry.source_id == source_id,
            )
        )

    async def credit_for_badge(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        user_badge_id: uuid.UUID,
        badge_name: str,
        amount: int,
        commit: bool = True,
    ) -> CreditLedgerEntry | None:
        """Credita Créditos pela conquista de uma Badge de forma idempotente."""
        if amount <= 0:
            return None

        source_id = str(user_badge_id)
        existing = await self._get_by_source(session, user_id, BADGE_AWARD_SOURCE_TYPE, source_id)
        if existing is not None:
            return existing

        entry = CreditLedgerEntry(
            user_id=user_id,
            delta=amount,
            source_type=BADGE_AWARD_SOURCE_TYPE,
            source_id=source_id,
            description=f"Badge conquistada: {badge_name}"[:255],
        )
        session.add(entry)
        if not commit:
            await session.flush()
            return entry

        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return await self._get_by_source(session, user_id, BADGE_AWARD_SOURCE_TYPE, source_id)

        await session.refresh(entry)
        return entry

    async def debit_atomic(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        amount: int,
        source_type: str,
        source_id: str,
        description: str,
    ) -> CreditLedgerEntry:
        """Debita Créditos garantindo idempotência e saldo não negativo."""
        if amount <= 0:
            raise BadRequestError("O valor do débito deve ser maior que zero")

        existing = await self._get_by_source(session, user_id, source_type, source_id)
        if existing is not None:
            return existing

        balance = await self.get_balance(session, user_id)
        if balance < amount:
            raise ConflictError("Saldo de Créditos insuficiente")

        entry = CreditLedgerEntry(
            user_id=user_id,
            delta=-amount,
            source_type=source_type,
            source_id=source_id,
            description=description[:255],
        )
        session.add(entry)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            recovered = await self._get_by_source(session, user_id, source_type, source_id)
            if recovered is not None:
                return recovered
            raise ConflictError("Não foi possível concluir o débito de Créditos") from None

        await session.refresh(entry)
        return entry

    async def list_extrato(
        self, session: AsyncSession, user_id: uuid.UUID, limit: int = 50
    ) -> CreditExtratoRead:
        saldo = await self.get_balance(session, user_id)
        rows = list(
            await session.scalars(
                select(CreditLedgerEntry)
                .where(CreditLedgerEntry.user_id == user_id)
                .order_by(CreditLedgerEntry.created_at.desc(), CreditLedgerEntry.id.desc())
                .limit(limit)
            )
        )
        return CreditExtratoRead(
            saldo=saldo,
            items=[CreditLedgerEntryRead.model_validate(row) for row in rows],
        )


creditos_manager = CreditosManager()
