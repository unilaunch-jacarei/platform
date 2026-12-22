"""Testes de manager da Contratação (#177): Vaga, Constraint e Candidatura."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.boards.manager import BoardManager
from backend.domains.boards.models import BoardMember, BoardRole, EstadoProjeto
from backend.domains.boards.schemas import BoardCreate, BoardMemberCreate, BoardUpdate
from backend.domains.contratacao.manager import ContratacaoManager
from backend.domains.contratacao.models import Candidatura, Constraint
from backend.domains.contratacao.schemas import (
    ConstraintCreate,
    ConstraintUpdate,
    VagaCreate,
    VagaUpdate,
)
from backend.domains.usuarios.models import PapelConta, User
from backend.error import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)


@pytest_asyncio.fixture
async def contratacao_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def gerente(contratacao_session: AsyncSession) -> User:
    user = User(
        email="gerente@example.com",
        hashed_password="hash",
        nome="Gerente",
        is_active=True,
        papel_conta=PapelConta.GERENTE,
    )
    contratacao_session.add(user)
    await contratacao_session.commit()
    await contratacao_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def desenvolvedor(contratacao_session: AsyncSession) -> User:
    user = User(
        email="dev@example.com",
        hashed_password="hash",
        nome="Dev",
        is_active=True,
        papel_conta=PapelConta.DESENVOLVEDOR,
    )
    contratacao_session.add(user)
    await contratacao_session.commit()
    await contratacao_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def outro_desenvolvedor(contratacao_session: AsyncSession) -> User:
    user = User(
        email="dev2@example.com",
        hashed_password="hash",
        nome="Dev 2",
        is_active=True,
        papel_conta=PapelConta.DESENVOLVEDOR,
    )
    contratacao_session.add(user)
    await contratacao_session.commit()
    await contratacao_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def projeto(contratacao_session: AsyncSession, gerente: User):
    manager = BoardManager()
    board = await manager.create(
        contratacao_session,
        BoardCreate(title="Projeto em Contratação", desafio="Construir uma API", prazo_dias=30),
        owner_id=gerente.id,
    )
    return board


@pytest_asyncio.fixture
async def vaga(contratacao_session: AsyncSession, projeto):
    manager = ContratacaoManager()
    return await manager.create_vaga(
        contratacao_session,
        projeto.id,
        VagaCreate(
            titulo="Desenvolvedor Backend",
            descricao="API em FastAPI",
            quantidade_pessoas=2,
            pagamento_por_hora=50,
            desafio="Construir endpoints",
            prazo_dias=30,
            constraint=ConstraintCreate(tipo="dedicacao_exclusiva_horas_dia", horas_por_dia=4),
        ),
    )


# --- Board: Estado do Projeto, desafio e prazo ---


@pytest.mark.asyncio
async def test_board_nasce_contratando_com_desafio_e_prazo(contratacao_session, gerente):
    board = await BoardManager().create(
        contratacao_session,
        BoardCreate(title="Novo Projeto", desafio="Desafio", prazo_dias=15),
        owner_id=gerente.id,
    )
    assert board.estado == EstadoProjeto.CONTRATANDO
    assert board.desafio == "Desafio"
    assert board.prazo_dias == 15


@pytest.mark.asyncio
async def test_board_update_muda_estado(contratacao_session, projeto):
    updated = await BoardManager().update(
        contratacao_session,
        projeto.id,
        BoardUpdate(estado=EstadoProjeto.EM_ANDAMENTO),
    )
    assert updated.estado == EstadoProjeto.EM_ANDAMENTO


# --- Vagas ---


@pytest.mark.asyncio
async def test_create_vaga_com_constraint(contratacao_session, projeto, vaga):
    assert vaga.id is not None
    assert vaga.titulo == "Desenvolvedor Backend"
    assert vaga.board_id == projeto.id
    assert vaga.constraint is not None
    assert vaga.constraint.tipo == "dedicacao_exclusiva_horas_dia"
    assert vaga.constraint.horas_por_dia == 4


@pytest.mark.asyncio
async def test_create_vaga_exige_projeto_em_contratacao(contratacao_session, projeto):
    await BoardManager().update(
        contratacao_session, projeto.id, BoardUpdate(estado=EstadoProjeto.EM_ANDAMENTO)
    )
    with pytest.raises(BadRequestError, match="Contratação"):
        await ContratacaoManager().create_vaga(
            contratacao_session, projeto.id, VagaCreate(titulo="Vaga")
        )


@pytest.mark.asyncio
async def test_update_vaga_exige_projeto_em_contratacao(contratacao_session, projeto, vaga):
    await BoardManager().update(
        contratacao_session, projeto.id, BoardUpdate(estado=EstadoProjeto.EM_ANDAMENTO)
    )
    with pytest.raises(BadRequestError, match="Contratação"):
        await ContratacaoManager().update_vaga(
            contratacao_session, vaga.id, VagaUpdate(pagamento_por_hora=80)
        )


@pytest.mark.asyncio
async def test_create_vaga_board_inexistente(contratacao_session):
    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await ContratacaoManager().create_vaga(
            contratacao_session, uuid.uuid4(), VagaCreate(titulo="Vaga")
        )


@pytest.mark.asyncio
async def test_list_and_update_and_delete_vaga(contratacao_session, projeto, vaga):
    manager = ContratacaoManager()
    vagas = await manager.list_vagas_by_board(contratacao_session, projeto.id)
    assert [v.id for v in vagas] == [vaga.id]
    assert vagas[0].constraint is not None

    updated = await manager.update_vaga(
        contratacao_session, vaga.id, VagaUpdate(pagamento_por_hora=80)
    )
    assert updated.pagamento_por_hora == 80

    await manager.delete_vaga(contratacao_session, vaga.id)
    assert await manager.list_vagas_by_board(contratacao_session, projeto.id) == []


@pytest.mark.asyncio
async def test_update_vaga_inexistente(contratacao_session):
    with pytest.raises(NotFoundError, match="Vaga não encontrada"):
        await ContratacaoManager().update_vaga(
            contratacao_session, uuid.uuid4(), VagaUpdate(titulo="X")
        )


# --- Constraint ---


@pytest.mark.asyncio
async def test_constraint_e_unica_por_vaga(contratacao_session, vaga):
    manager = ContratacaoManager()
    with pytest.raises(ConflictError, match="já possui uma Constraint"):
        await manager.create_constraint(
            contratacao_session,
            vaga.id,
            ConstraintCreate(tipo="horario_fixo", horario_inicio="08:00", horario_fim="12:00"),
        )


@pytest.mark.asyncio
async def test_create_update_delete_constraint_de_vaga_sem_constraint(contratacao_session, projeto):
    manager = ContratacaoManager()
    vaga = await manager.create_vaga(contratacao_session, projeto.id, VagaCreate(titulo="Vaga"))

    constraint = await manager.create_constraint(
        contratacao_session,
        vaga.id,
        ConstraintCreate(
            tipo="horario_fixo", horario_inicio="08:00", horario_fim="12:00", dias_semana="seg, qua"
        ),
    )
    assert constraint.tipo == "horario_fixo"

    updated = await manager.update_constraint(
        contratacao_session, constraint.id, ConstraintUpdate(horas_por_dia=4)
    )
    assert updated.horas_por_dia == 4

    await manager.delete_constraint(contratacao_session, constraint.id)
    assert (
        await contratacao_session.scalar(select(Constraint).where(Constraint.id == constraint.id))
        is None
    )


@pytest.mark.asyncio
async def test_delete_constraint_inexistente(contratacao_session):
    with pytest.raises(NotFoundError, match="Constraint não encontrada"):
        await ContratacaoManager().delete_constraint(contratacao_session, uuid.uuid4())


# --- Candidaturas ---


@pytest.mark.asyncio
async def test_desenvolvedor_cria_e_retira_candidatura(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(
        contratacao_session, vaga.id, desenvolvedor, mensagem="Quero participar"
    )
    assert candidatura.status == "pendente"
    assert candidatura.candidato_id == desenvolvedor.id

    await manager.withdraw_candidatura(contratacao_session, candidatura.id, desenvolvedor.id)
    assert await manager.list_candidaturas_by_vaga(contratacao_session, vaga.id) == []


@pytest.mark.asyncio
async def test_candidatura_unica_por_pessoa_por_vaga(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    with pytest.raises(ConflictError, match="já se candidatou"):
        await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)


@pytest.mark.asyncio
async def test_outro_desenvolvedor_pode_se_candidatar(
    contratacao_session, vaga, desenvolvedor, outro_desenvolvedor
):
    manager = ContratacaoManager()
    await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    outra = await manager.create_candidatura(contratacao_session, vaga.id, outro_desenvolvedor)
    assert outra.candidato_id == outro_desenvolvedor.id
    assert len(await manager.list_candidaturas_by_vaga(contratacao_session, vaga.id)) == 2


@pytest.mark.asyncio
async def test_apenas_desenvolvedor_se_candidata(contratacao_session, vaga, gerente):
    with pytest.raises(ForbiddenError, match="Apenas Desenvolvedores"):
        await ContratacaoManager().create_candidatura(contratacao_session, vaga.id, gerente)


@pytest.mark.asyncio
async def test_candidatura_exige_projeto_em_contratacao(
    contratacao_session, projeto, vaga, desenvolvedor
):
    await BoardManager().update(
        contratacao_session, projeto.id, BoardUpdate(estado=EstadoProjeto.CONCLUIDO)
    )
    with pytest.raises(ForbiddenError, match="não está em Contratação"):
        await ContratacaoManager().create_candidatura(contratacao_session, vaga.id, desenvolvedor)


@pytest.mark.asyncio
async def test_retirar_candidatura_de_outra_pessoa(
    contratacao_session, vaga, desenvolvedor, outro_desenvolvedor
):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    with pytest.raises(ForbiddenError, match="sua própria Candidatura"):
        await manager.withdraw_candidatura(
            contratacao_session, candidatura.id, outro_desenvolvedor.id
        )


@pytest.mark.asyncio
async def test_retirar_candidatura_inexistente(contratacao_session, desenvolvedor):
    with pytest.raises(NotFoundError, match="Candidatura não encontrada"):
        await ContratacaoManager().withdraw_candidatura(
            contratacao_session, uuid.uuid4(), desenvolvedor.id
        )


@pytest.mark.asyncio
async def test_selecionar_candidatura_vira_member(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)

    selecionada = await manager.select_candidatura(
        contratacao_session, candidatura.id, selecionador_id=desenvolvedor.id
    )
    assert selecionada.status == "selecionada"
    assert selecionada.selecionada_em is not None
    assert selecionada.selecionada_por_id == desenvolvedor.id

    member = await contratacao_session.scalar(
        select(BoardMember).where(
            BoardMember.board_id == vaga.board_id,
            BoardMember.user_id == desenvolvedor.id,
        )
    )
    assert member is not None
    assert member.role == BoardRole.MEMBER


@pytest.mark.asyncio
async def test_selecionar_candidatura_exige_projeto_em_contratacao(
    contratacao_session, projeto, vaga, desenvolvedor, gerente
):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    await BoardManager().update(
        contratacao_session, projeto.id, BoardUpdate(estado=EstadoProjeto.EM_ANDAMENTO)
    )

    with pytest.raises(BadRequestError, match="Contratação"):
        await manager.select_candidatura(
            contratacao_session, candidatura.id, selecionador_id=gerente.id
        )

    # Nem a Candidatura muda nem o candidato vira Membro do Projeto.
    recarregada = await contratacao_session.scalar(
        select(Candidatura).where(Candidatura.id == candidatura.id)
    )
    assert recarregada is not None
    assert recarregada.status == "pendente"
    assert recarregada.selecionada_em is None
    membro = await contratacao_session.scalar(
        select(BoardMember).where(
            BoardMember.board_id == vaga.board_id,
            BoardMember.user_id == desenvolvedor.id,
        )
    )
    assert membro is None


@pytest.mark.asyncio
async def test_selecionar_candidatura_nao_duplica_member(
    contratacao_session, vaga, desenvolvedor, gerente
):
    manager = ContratacaoManager()
    # Já era membro antes de se candidatar.
    await BoardManager().add_member(
        contratacao_session,
        vaga.board_id,
        BoardMemberCreate(user_id=desenvolvedor.id, role=BoardRole.VIEWER),
    )
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    await manager.select_candidatura(
        contratacao_session, candidatura.id, selecionador_id=gerente.id
    )
    members = await contratacao_session.scalars(
        select(BoardMember).where(
            BoardMember.board_id == vaga.board_id,
            BoardMember.user_id == desenvolvedor.id,
        )
    )
    assert len(members.all()) == 1


@pytest.mark.asyncio
async def test_rejeitar_candidatura(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    rejeitada = await manager.reject_candidatura(contratacao_session, candidatura.id)
    assert rejeitada.status == "rejeitada"


@pytest.mark.asyncio
async def test_rejeitar_candidatura_selecionada(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    await manager.select_candidatura(contratacao_session, candidatura.id, desenvolvedor.id)
    with pytest.raises(ConflictError, match="já selecionada"):
        await manager.reject_candidatura(contratacao_session, candidatura.id)


@pytest.mark.asyncio
async def test_retirar_candidatura_selecionada(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    candidatura = await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)
    await manager.select_candidatura(contratacao_session, candidatura.id, desenvolvedor.id)
    with pytest.raises(ConflictError, match="já selecionada"):
        await manager.withdraw_candidatura(contratacao_session, candidatura.id, desenvolvedor.id)


@pytest.mark.asyncio
async def test_list_candidaturas_e_vitrine(contratacao_session, vaga, desenvolvedor):
    manager = ContratacaoManager()
    await manager.create_candidatura(contratacao_session, vaga.id, desenvolvedor)

    por_board = await manager.list_candidaturas_by_board(contratacao_session, vaga.board_id)
    assert len(por_board) == 1
    por_candidato = await manager.list_candidaturas_by_candidato(
        contratacao_session, desenvolvedor.id
    )
    assert len(por_candidato) == 1

    vitrine = await manager.list_vitrine(contratacao_session)
    assert len(vitrine) == 1
    payload = manager.to_vitrine_read(vitrine[0])
    assert payload.board.title == "Projeto em Contratação"
    assert payload.board.estado == "contratando"
    assert payload.constraint is not None
    assert payload.candidaturas_count == 1


@pytest.mark.asyncio
async def test_vitrine_exclui_projetos_fora_de_contratacao(
    contratacao_session, projeto, vaga, gerente
):
    await BoardManager().update(
        contratacao_session, projeto.id, BoardUpdate(estado=EstadoProjeto.CONCLUIDO)
    )
    assert await ContratacaoManager().list_vitrine(contratacao_session) == []
