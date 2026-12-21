"""Presença própria: leitura e alteração do estado escolhido pelo usuário."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.presenca.models import PRESENCA_PADRAO, EstadoPresenca
from backend.domains.presenca.schemas import PresencaRead
from backend.domains.usuarios.models import User


class PresencaManager:
    """Estado de Presença do próprio usuário (``online`` | ``focado`` | ``invisivel``)."""

    async def obter(self, user: User) -> PresencaRead:
        estado = EstadoPresenca(user.presenca or PRESENCA_PADRAO)
        return PresencaRead(estado=estado)

    async def atualizar(
        self, session: AsyncSession, user: User, estado: EstadoPresenca
    ) -> PresencaRead:
        user.presenca = EstadoPresenca(estado).value
        await session.commit()
        return PresencaRead(estado=EstadoPresenca(user.presenca))


presenca_manager = PresencaManager()
