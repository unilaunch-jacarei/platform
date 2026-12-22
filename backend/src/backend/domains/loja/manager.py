from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.creditos.manager import creditos_manager
from backend.domains.loja.models import (
    CATEGORIAS_COSMETICO,
    COSMETICO_PURCHASE_SOURCE_TYPE,
    Cosmetico,
    UsuarioCosmetico,
    UsuarioEquipamento,
    utcnow,
)
from backend.domains.loja.schemas import (
    CategoriaCosmetico,
    CompraCosmeticoResponse,
    CosmeticoEquipadoRead,
    CosmeticoItemRead,
    EquipamentosRead,
    LojaCatalogoRead,
)
from backend.domains.usuarios.models import User
from backend.error import BadRequestError, ForbiddenError, NotFoundError

_RARIDADE_ORDER = {"comum": 0, "rara": 1, "epica": 2, "lendaria": 3}
_CATEGORIA_ORDER = {"moldura": 0, "capa": 1, "efeito": 2, "titulo": 3}


def _empty_equipped_map() -> dict[str, CosmeticoEquipadoRead | None]:
    return {categoria: None for categoria in CATEGORIAS_COSMETICO}


def _to_item_read(
    cosmetico: Cosmetico,
    *,
    owned: bool,
    equipped: bool,
) -> CosmeticoItemRead:
    return CosmeticoItemRead(
        id=cosmetico.id,
        slug=cosmetico.slug,
        nome=cosmetico.nome,
        descricao=cosmetico.descricao,
        categoria=cosmetico.categoria,  # type: ignore[arg-type]
        raridade=cosmetico.raridade,  # type: ignore[arg-type]
        preco_creditos=cosmetico.preco_creditos,
        token_key=cosmetico.token_key,
        owned=owned,
        equipped=equipped,
    )


def _to_equipado_read(cosmetico: Cosmetico) -> CosmeticoEquipadoRead:
    return CosmeticoEquipadoRead(
        id=cosmetico.id,
        slug=cosmetico.slug,
        nome=cosmetico.nome,
        raridade=cosmetico.raridade,  # type: ignore[arg-type]
        token_key=cosmetico.token_key,
        categoria=cosmetico.categoria,  # type: ignore[arg-type]
    )


class LojaManager:
    """Catálogo, compras atômicas e equipamentos de Cosméticos."""

    async def list_catalog(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        categoria: CategoriaCosmetico | None = None,
    ) -> LojaCatalogoRead:
        stmt = select(Cosmetico)
        if categoria is not None:
            stmt = stmt.where(Cosmetico.categoria == categoria)

        cosmeticos = list(await session.scalars(stmt))
        cosmeticos.sort(
            key=lambda c: (
                _CATEGORIA_ORDER.get(c.categoria, 99),
                _RARIDADE_ORDER.get(c.raridade, 99),
                c.preco_creditos,
                c.nome,
            )
        )

        owned_ids = set(
            await session.scalars(
                select(UsuarioCosmetico.cosmetico_id).where(UsuarioCosmetico.user_id == user_id)
            )
        )
        equipped_ids = set(
            await session.scalars(
                select(UsuarioEquipamento.cosmetico_id).where(UsuarioEquipamento.user_id == user_id)
            )
        )
        saldo = await creditos_manager.get_balance(session, user_id)

        items = [
            _to_item_read(
                cosmetico,
                owned=cosmetico.id in owned_ids,
                equipped=cosmetico.id in equipped_ids,
            )
            for cosmetico in cosmeticos
        ]
        return LojaCatalogoRead(saldo=saldo, items=items)

    async def get_equipped_map(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
    ) -> dict[str, CosmeticoEquipadoRead | None]:
        """Retorna os Cosméticos equipados por categoria para um usuário."""
        result = _empty_equipped_map()
        rows = (
            await session.execute(
                select(UsuarioEquipamento.categoria, Cosmetico)
                .join(Cosmetico, Cosmetico.id == UsuarioEquipamento.cosmetico_id)
                .where(UsuarioEquipamento.user_id == user_id)
            )
        ).all()

        for categoria, cosmetico in rows:
            if categoria in result:
                result[categoria] = _to_equipado_read(cosmetico)
        return result

    async def get_equipped_map_batch(
        self,
        session: AsyncSession,
        user_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, dict[str, CosmeticoEquipadoRead | None]]:
        """Retorna os Cosméticos equipados em lote para múltiplos usuários."""
        unique_ids = list(dict.fromkeys(user_ids))
        result: dict[uuid.UUID, dict[str, CosmeticoEquipadoRead | None]] = {
            uid: _empty_equipped_map() for uid in unique_ids
        }
        if not unique_ids:
            return result

        rows = (
            await session.execute(
                select(UsuarioEquipamento.user_id, UsuarioEquipamento.categoria, Cosmetico)
                .join(Cosmetico, Cosmetico.id == UsuarioEquipamento.cosmetico_id)
                .where(UsuarioEquipamento.user_id.in_(unique_ids))
            )
        ).all()

        for uid, categoria, cosmetico in rows:
            user_map = result.get(uid)
            if user_map is not None and categoria in user_map:
                user_map[categoria] = _to_equipado_read(cosmetico)
        return result

    async def comprar_cosmetico(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        cosmetico_id: uuid.UUID,
    ) -> CompraCosmeticoResponse:
        """Compra atômica e idempotente de um Cosmético usando Créditos."""
        # Serializa compras do mesmo participante no banco (PostgreSQL) para que
        # duas compras concorrentes não leiam o mesmo saldo e deixem o ledger negativo.
        await session.execute(select(User.id).where(User.id == user_id).with_for_update())
        cosmetico = await session.get(Cosmetico, cosmetico_id)
        if cosmetico is None:
            raise NotFoundError("Cosmético não encontrado")

        existing_ownership = await session.scalar(
            select(UsuarioCosmetico).where(
                UsuarioCosmetico.user_id == user_id,
                UsuarioCosmetico.cosmetico_id == cosmetico_id,
            )
        )
        if existing_ownership is not None:
            equipped_id = await session.scalar(
                select(UsuarioEquipamento.cosmetico_id).where(
                    UsuarioEquipamento.user_id == user_id,
                    UsuarioEquipamento.categoria == cosmetico.categoria,
                )
            )
            saldo = await creditos_manager.get_balance(session, user_id)
            return CompraCosmeticoResponse(
                already_owned=True,
                saldo=saldo,
                item=_to_item_read(
                    cosmetico,
                    owned=True,
                    equipped=equipped_id == cosmetico.id,
                ),
            )

        if cosmetico.preco_creditos > 0:
            await creditos_manager.debit_atomic(
                session,
                user_id=user_id,
                amount=cosmetico.preco_creditos,
                source_type=COSMETICO_PURCHASE_SOURCE_TYPE,
                source_id=str(cosmetico.id),
                description=f"Compra: {cosmetico.nome}",
            )

        ownership = UsuarioCosmetico(user_id=user_id, cosmetico_id=cosmetico.id)
        session.add(ownership)
        already_owned = False
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            already_owned = True

        equipped_id = await session.scalar(
            select(UsuarioEquipamento.cosmetico_id).where(
                UsuarioEquipamento.user_id == user_id,
                UsuarioEquipamento.categoria == cosmetico.categoria,
            )
        )
        saldo = await creditos_manager.get_balance(session, user_id)
        return CompraCosmeticoResponse(
            already_owned=already_owned,
            saldo=saldo,
            item=_to_item_read(
                cosmetico,
                owned=True,
                equipped=equipped_id == cosmetico.id,
            ),
        )

    async def equipar_cosmetico(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        categoria: CategoriaCosmetico,
        cosmetico_id: uuid.UUID | None,
    ) -> EquipamentosRead:
        """Equipa ou desequipa um Cosmético na categoria informada."""
        if cosmetico_id is None:
            await session.execute(
                delete(UsuarioEquipamento).where(
                    UsuarioEquipamento.user_id == user_id,
                    UsuarioEquipamento.categoria == categoria,
                )
            )
            await session.commit()
            return EquipamentosRead(**await self.get_equipped_map(session, user_id))

        cosmetico = await session.get(Cosmetico, cosmetico_id)
        if cosmetico is None:
            raise NotFoundError("Cosmético não encontrado")

        if cosmetico.categoria != categoria:
            raise BadRequestError("Este Cosmético não pertence à categoria selecionada")

        ownership = await session.scalar(
            select(UsuarioCosmetico).where(
                UsuarioCosmetico.user_id == user_id,
                UsuarioCosmetico.cosmetico_id == cosmetico_id,
            )
        )
        if ownership is None:
            raise ForbiddenError("Você ainda não possui este Cosmético")

        existing = await session.scalar(
            select(UsuarioEquipamento).where(
                UsuarioEquipamento.user_id == user_id,
                UsuarioEquipamento.categoria == categoria,
            )
        )
        if existing is None:
            session.add(
                UsuarioEquipamento(
                    user_id=user_id,
                    categoria=categoria,
                    cosmetico_id=cosmetico_id,
                    equipped_at=utcnow(),
                )
            )
        else:
            existing.cosmetico_id = cosmetico_id
            existing.equipped_at = utcnow()

        await session.commit()
        return EquipamentosRead(**await self.get_equipped_map(session, user_id))


loja_manager = LojaManager()
