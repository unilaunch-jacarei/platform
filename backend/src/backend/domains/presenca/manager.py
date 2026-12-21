"""Presença: preferência própria, heartbeat e leitura ao vivo de Conexões/colegas."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.boards.models import Board
from backend.domains.conexoes.manager import conexao_manager
from backend.domains.conexoes.models import Conexao
from backend.domains.ponto.models import TimeEntry
from backend.domains.presenca.models import PRESENCA_PADRAO, PRESENCA_TTL, EstadoPresenca
from backend.domains.presenca.schemas import (
    EstadoPresencaPublico,
    PresencaAtivoRead,
    PresencaPingRead,
    PresencaRead,
)
from backend.domains.usuarios.models import User


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _display_name(user: User) -> str:
    nome = (user.nome or "").strip()
    return nome if nome else "Participante"


class PresencaManager:
    """Gerencia o estado escolhido, heartbeat e lista de Ativos agora."""

    async def obter(self, user: User) -> PresencaRead:
        estado = EstadoPresenca(user.presenca or PRESENCA_PADRAO)
        return PresencaRead(estado=estado)

    async def atualizar(
        self, session: AsyncSession, user: User, estado: EstadoPresenca
    ) -> PresencaRead:
        user.presenca = EstadoPresenca(estado).value
        await session.commit()
        return PresencaRead(estado=EstadoPresenca(user.presenca))

    async def registrar_ping(
        self,
        session: AsyncSession,
        user: User,
        atividade: str | None = None,
        projeto_id: uuid.UUID | None = None,
    ) -> PresencaPingRead:
        now = datetime.now(UTC)
        cleaned = atividade.strip() if atividade is not None else None
        user.presenca_atividade = cleaned or None
        user.presenca_projeto_id = projeto_id
        user.presenca_visto_em = now
        await session.commit()
        return PresencaPingRead(ok=True, visto_em=now)

    async def listar_ativos(
        self,
        session: AsyncSession,
        user: User,
        *,
        now: datetime | None = None,
    ) -> list[PresencaAtivoRead]:
        now_utc = _as_utc(now) or datetime.now(UTC)

        seguindo_ids = set(
            (
                await session.scalars(
                    select(Conexao.seguido_id).where(Conexao.seguidor_id == user.id)
                )
            ).all()
        )
        seguidores_ids = set(
            (
                await session.scalars(
                    select(Conexao.seguidor_id).where(Conexao.seguido_id == user.id)
                )
            ).all()
        )
        colegas_users = await conexao_manager.colegas(session, user.id)
        colegas_ids = {u.id for u in colegas_users}

        alvo_ids = (seguindo_ids | seguidores_ids | colegas_ids) - {user.id}
        if not alvo_ids:
            return []

        usuarios = list(
            (await session.scalars(select(User).where(User.id.in_(alvo_ids)))).all()
        )

        open_entries = list(
            (
                await session.scalars(
                    select(TimeEntry).where(
                        TimeEntry.user_id.in_(alvo_ids),
                        TimeEntry.ended_at.is_(None),
                    )
                )
            ).all()
        )
        ponto_por_usuario: dict[uuid.UUID, TimeEntry] = {
            entry.user_id: entry for entry in open_entries
        }

        board_ids: set[uuid.UUID] = {entry.board_id for entry in open_entries}
        for u in usuarios:
            if u.presenca_projeto_id is not None:
                board_ids.add(u.presenca_projeto_id)

        board_titles: dict[uuid.UUID, str] = {}
        if board_ids:
            rows = (
                await session.execute(
                    select(Board.id, Board.title).where(Board.id.in_(board_ids))
                )
            ).all()
            board_titles = {row[0]: row[1] for row in rows}

        resultado: list[PresencaAtivoRead] = []
        for u in usuarios:
            preferencia = u.presenca or PRESENCA_PADRAO.value
            visto_em = _as_utc(u.presenca_visto_em)
            entry = ponto_por_usuario.get(u.id)

            estado: EstadoPresencaPublico = "offline"
            ativo = False
            atividade: str | None = None
            projeto_id: uuid.UUID | None = None
            projeto_titulo: str | None = None
            visto_publico: datetime | None = None

            if preferencia == EstadoPresenca.INVISIVEL.value:
                # Privacidade total: Invisível oculta status, rota e Ponto para terceiros.
                estado = "offline"
                ativo = False
            elif entry is not None:
                # Ponto ativo vence atividade por rota e independe do TTL de ping.
                projeto_id = entry.board_id
                projeto_titulo = board_titles.get(entry.board_id)
                estado = "focado"
                ativo = True
                atividade = (
                    f"Trabalhando em {projeto_titulo}"
                    if projeto_titulo
                    else "Trabalhando no Ponto"
                )
                visto_publico = visto_em or _as_utc(entry.started_at)
            elif visto_em is not None and (now_utc - visto_em) <= PRESENCA_TTL:
                estado = "focado" if preferencia == EstadoPresenca.FOCADO.value else "online"
                ativo = True
                atividade = u.presenca_atividade
                projeto_id = u.presenca_projeto_id
                projeto_titulo = (
                    board_titles.get(u.presenca_projeto_id)
                    if u.presenca_projeto_id is not None
                    else None
                )
                visto_publico = visto_em

            resultado.append(
                PresencaAtivoRead(
                    usuario_id=u.id,
                    nome=_display_name(u),
                    papel_conta=u.papel_conta,
                    estado=estado,
                    ativo=ativo,
                    atividade=atividade,
                    projeto_id=projeto_id,
                    projeto_titulo=projeto_titulo,
                    visto_em=visto_publico,
                    seguindo=u.id in seguindo_ids,
                    me_segue=u.id in seguidores_ids,
                    colega=u.id in colegas_ids,
                )
            )

        ordem_estado = {"focado": 0, "online": 1, "offline": 2}
        resultado.sort(key=lambda item: (ordem_estado[item.estado], item.nome.lower()))
        return resultado


presenca_manager = PresencaManager()
