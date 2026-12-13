from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.configuracoes.models import PreferenciasUsuario, Tema


@dataclass(frozen=True, slots=True)
class Preferencias:
    """Valor das preferências de uma conta, com os padrões aplicados."""

    tema: Tema = Tema.DARK
    notificar_interacoes: bool = True
    notificar_badges: bool = True
    notificar_tarefas: bool = True


PADRAO = Preferencias()


class PreferenciasManager:
    """Lê e grava as preferências de Configurações de um usuário."""

    async def ler(self, session: AsyncSession, user_id: UUID) -> Preferencias:
        linha = await session.scalar(
            select(PreferenciasUsuario).where(PreferenciasUsuario.user_id == user_id)
        )
        if linha is None:
            return PADRAO
        return Preferencias(
            tema=Tema(linha.tema),
            notificar_interacoes=linha.notificar_interacoes,
            notificar_badges=linha.notificar_badges,
            notificar_tarefas=linha.notificar_tarefas,
        )

    async def salvar(
        self, session: AsyncSession, user_id: UUID, preferencias: Preferencias
    ) -> Preferencias:
        linha = await session.scalar(
            select(PreferenciasUsuario).where(PreferenciasUsuario.user_id == user_id)
        )
        if linha is None:
            linha = PreferenciasUsuario(user_id=user_id)
            session.add(linha)
        linha.tema = preferencias.tema
        linha.notificar_interacoes = preferencias.notificar_interacoes
        linha.notificar_badges = preferencias.notificar_badges
        linha.notificar_tarefas = preferencias.notificar_tarefas
        await session.commit()
        return preferencias


preferencias_manager = PreferenciasManager()
