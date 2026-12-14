import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from board_helpers import coluna_por_status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.boards.manager import BoardManager
from backend.domains.boards.models import (
    BoardColumnStatus,
    BoardRole,
    TaskAuditLog,
    TaskPriority,
    TaskTechnology,
    Technology,
)
from backend.domains.boards.schemas import (
    BoardColumnCreate,
    BoardColumnUpdate,
    BoardCreate,
    BoardMemberCreate,
    BoardUpdate,
    TaskCreate,
    TaskUpdate,
)
from backend.domains.leads.models import CatalogStatus, InterestArea
from backend.domains.usuarios.models import User
from backend.error import ConflictError, NotFoundError, UnprocessableEntityError


@pytest_asyncio.fixture
async def board_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def board_user(board_session: AsyncSession) -> User:
    user = User(
        email="test_board_user@example.com",
        hashed_password="hashed_dummy_password",
        nome="Board User",
        is_active=True,
        is_superuser=True,
    )
    board_session.add(user)
    await board_session.commit()
    await board_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_create_and_get_board(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    data = BoardCreate(title="Sprint 1 Board", description="Board for sprint 1 tasks")

    board = await manager.create(board_session, data, owner_id=board_user.id)
    assert board.id is not None
    assert board.title == "Sprint 1 Board"
    assert board.description == "Board for sprint 1 tasks"
    assert board.owner_id == board_user.id
    assert len(board.columns) == 7
    assert [(c.name, c.status, c.position) for c in board.columns] == [
        ("Backlog", BoardColumnStatus.BACKLOG, 0),
        ("Em refinamento", BoardColumnStatus.REFINEMENT, 1),
        ("A Fazer", BoardColumnStatus.TODO, 2),
        ("Em andamento", BoardColumnStatus.IN_PROGRESS, 3),
        ("Pronto pra testes", BoardColumnStatus.READY_FOR_TESTING, 4),
        ("Em teste", BoardColumnStatus.TESTING, 5),
        ("Concluído", BoardColumnStatus.DONE, 6),
    ]

    fetched = await manager.get(board_session, board.id)
    assert fetched.id == board.id
    assert fetched.title == "Sprint 1 Board"
    assert fetched.owner_id == board_user.id


@pytest.mark.asyncio
async def test_get_board_not_found(board_session: AsyncSession):
    manager = BoardManager()
    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await manager.get(board_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_list_boards_ordering(board_session: AsyncSession, board_user: User):
    manager = BoardManager()

    # Empty list
    empty_list = await manager.list(board_session)
    assert empty_list == []

    # Create 2 boards with distinct created_at
    board1 = await manager.create(
        board_session, BoardCreate(title="First Board"), owner_id=board_user.id
    )
    board1.created_at = datetime.now(UTC) - timedelta(days=1)
    await board_session.commit()

    board2 = await manager.create(
        board_session, BoardCreate(title="Second Board"), owner_id=board_user.id
    )

    boards = await manager.list(board_session)
    assert len(boards) == 2
    # Ordered by created_at desc
    assert [b.id for b in boards] == [board2.id, board1.id]


@pytest.mark.asyncio
async def test_update_board(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    board = await manager.create(
        board_session,
        BoardCreate(title="Original Title", description="Original Desc"),
        owner_id=board_user.id,
    )

    updated = await manager.update(
        board_session,
        board.id,
        BoardUpdate(title="Updated Title", description="Updated Desc"),
    )
    assert updated.title == "Updated Title"
    assert updated.description == "Updated Desc"

    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await manager.update(board_session, uuid.uuid4(), BoardUpdate(title="New"))


@pytest.mark.asyncio
async def test_delete_board(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="To Delete"), owner_id=board_user.id
    )

    await manager.delete(board_session, board.id)

    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await manager.get(board_session, board.id)

    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await manager.delete(board_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_column_crud_lifecycle(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Kanban Board"), owner_id=board_user.id
    )

    # 1. Create Column
    col_data = BoardColumnCreate(board_id=board.id, name="To Do", position=0)
    col = await manager.create_column(board_session, col_data)
    assert col.id is not None
    assert col.name == "To Do"
    assert col.board_id == board.id
    assert col.position == 0
    assert col.tasks == []

    # Create Column for non-existent board raises NotFoundError
    with pytest.raises(NotFoundError, match="Board não encontrado"):
        await manager.create_column(
            board_session, BoardColumnCreate(board_id=uuid.uuid4(), name="Invalid")
        )

    # 2. Update Column
    updated_col = await manager.update_column(
        board_session, col.id, BoardColumnUpdate(name="In Progress", position=1)
    )
    assert updated_col.name == "In Progress"
    assert updated_col.position == 1

    # Update non-existent column
    with pytest.raises(NotFoundError, match="Coluna não encontrada"):
        await manager.update_column(
            board_session, uuid.uuid4(), BoardColumnUpdate(name="Nonexistent")
        )

    # 3. Delete Column
    await manager.delete_column(board_session, col.id)

    # Delete non-existent column
    with pytest.raises(NotFoundError, match="Coluna não encontrada"):
        await manager.delete_column(board_session, col.id)


@pytest.mark.asyncio
async def test_task_crud_lifecycle(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Task Board"), owner_id=board_user.id
    )
    col1 = await manager.create_column(
        board_session, BoardColumnCreate(board_id=board.id, name="Backlog", position=0)
    )
    col2 = await manager.create_column(
        board_session, BoardColumnCreate(board_id=board.id, name="Done", position=1)
    )

    # 1. Create Task (com user_id para auditoria)
    due = datetime.now(UTC) + timedelta(days=7)
    task_data = TaskCreate(
        column_id=col1.id,
        title="Implement Auth",
        description="Add JWT auth support",
        priority=TaskPriority.HIGH,
        due_date=due,
        position=0,
    )
    task = await manager.create_task(board_session, task_data, user_id=board_user.id)
    assert task.id is not None
    assert task.column_id == col1.id
    assert task.title == "Implement Auth"

    # Validar log de auditoria de criação
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert len(logs) == 1
    assert logs[0].action == "CREATED"
    assert logs[0].user_id == board_user.id

    # Create Task in non-existent column raises NotFoundError
    with pytest.raises(NotFoundError, match="Coluna de destino não encontrada"):
        await manager.create_task(
            board_session,
            TaskCreate(column_id=uuid.uuid4(), title="Orphan Task"),
            user_id=board_user.id,
        )

    # 2. Update Task
    updated_task = await manager.update_task(
        board_session,
        task.id,
        TaskUpdate(
            column_id=col2.id,
            title="Implement Auth (Complete)",
            priority=TaskPriority.URGENT,
            position=2,
        ),
        user_id=board_user.id,
    )
    assert updated_task.column_id == col2.id
    assert updated_task.title == "Implement Auth (Complete)"

    # Validar log de auditoria de atualização
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert len(logs) == 2
    assert logs[0].action == "UPDATED"

    # Update task with non-existent destination column raises NotFoundError
    with pytest.raises(NotFoundError, match="Coluna de destino não encontrada"):
        await manager.update_task(
            board_session, task.id, TaskUpdate(column_id=uuid.uuid4()), user_id=board_user.id
        )

    # Update non-existent task raises NotFoundError
    with pytest.raises(NotFoundError, match="Tarefa não encontrada"):
        await manager.update_task(
            board_session, uuid.uuid4(), TaskUpdate(title="Non-existent"), user_id=board_user.id
        )

    # 3. Delete Task
    await manager.delete_task(board_session, task.id, user_id=board_user.id)

    # Delete non-existent task raises NotFoundError
    with pytest.raises(NotFoundError, match="Tarefa não encontrada"):
        await manager.delete_task(board_session, task.id, user_id=board_user.id)


@pytest.mark.asyncio
async def test_delete_task_preserves_audit_logs(board_session: AsyncSession, board_user: User):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Audit Board"), owner_id=board_user.id
    )
    column = await manager.create_column(
        board_session, BoardColumnCreate(board_id=board.id, name="Backlog", position=0)
    )
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=column.id, title="Keep my history"),
        user_id=board_user.id,
    )

    await manager.delete_task(board_session, task.id, user_id=board_user.id)

    logs = list(
        await board_session.scalars(
            select(TaskAuditLog).where(TaskAuditLog.task_title == "Keep my history")
        )
    )
    assert sorted(log.action for log in logs) == ["CREATED", "DELETED"]
    assert all(log.task_id is None for log in logs)
    assert all(log.task_title == "Keep my history" for log in logs)


@pytest.mark.asyncio
async def test_create_task_in_done_column_marks_completed_at(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Completion Board"), owner_id=board_user.id
    )
    backlog = await manager.create_column(
        board_session,
        BoardColumnCreate(board_id=board.id, name="A Fazer", position=0),
    )
    done = await manager.create_column(
        board_session,
        BoardColumnCreate(
            board_id=board.id,
            name="Concluído",
            status=BoardColumnStatus.DONE,
            position=1,
        ),
    )

    pending = await manager.create_task(
        board_session,
        TaskCreate(column_id=backlog.id, title="Pendente"),
        user_id=board_user.id,
    )
    completed = await manager.create_task(
        board_session,
        TaskCreate(column_id=done.id, title="Concluída"),
        user_id=board_user.id,
    )

    assert pending.completed_at is None
    assert completed.completed_at is not None


@pytest.mark.asyncio
async def test_task_completion_timestamp_follows_done_column(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Transition Board"), owner_id=board_user.id
    )
    backlog = await manager.create_column(
        board_session, BoardColumnCreate(board_id=board.id, name="A Fazer", position=0)
    )
    review = await manager.create_column(
        board_session,
        BoardColumnCreate(
            board_id=board.id,
            name="Pronto pra testes",
            status=BoardColumnStatus.READY_FOR_TESTING,
            position=1,
        ),
    )
    done = await manager.create_column(
        board_session,
        BoardColumnCreate(
            board_id=board.id,
            name="Concluído",
            status=BoardColumnStatus.DONE,
            position=2,
        ),
    )
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=backlog.id, title="Entregar"),
        user_id=board_user.id,
    )
    assert task.completed_at is None

    completed = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=done.id), user_id=board_user.id
    )
    first_completion = completed.completed_at
    assert first_completion is not None
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert all("completed_at" not in (log.changes or "") for log in logs)

    renamed = await manager.update_task(
        board_session, task.id, TaskUpdate(title="Entregue"), user_id=board_user.id
    )
    assert renamed.completed_at == first_completion

    reopened = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=review.id), user_id=board_user.id
    )
    assert reopened.completed_at is None

    recompleted = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=done.id), user_id=board_user.id
    )
    assert recompleted.completed_at is not None
    assert recompleted.completed_at >= first_completion


@pytest.mark.asyncio
async def test_column_status_change_marks_and_clears_completed_at(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Column Status Board"), owner_id=board_user.id
    )
    column = await manager.create_column(
        board_session,
        BoardColumnCreate(board_id=board.id, name="Em andamento", position=0),
    )
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=column.id, title="Mover junto"),
        user_id=board_user.id,
    )
    assert task.completed_at is None

    await manager.update_column(
        board_session, column.id, BoardColumnUpdate(status=BoardColumnStatus.DONE)
    )
    await board_session.refresh(task)
    assert task.completed_at is not None

    await manager.update_column(
        board_session, column.id, BoardColumnUpdate(status=BoardColumnStatus.READY_FOR_TESTING)
    )
    await board_session.refresh(task)
    assert task.completed_at is None


@pytest.mark.asyncio
async def test_ultima_movimentacao_e_definida_na_criacao_e_so_muda_com_coluna(
    board_session: AsyncSession, board_user: User
):
    from backend.durations import as_utc

    manager = BoardManager()
    board = await manager.create(
        board_session, BoardCreate(title="Última movimentação"), owner_id=board_user.id
    )
    atual = board.columns[0]
    destino = board.columns[1]

    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=atual.id, title="Cartão enxuto"),
        user_id=board_user.id,
    )
    assert task.moved_at is not None

    anterior = datetime(2020, 1, 1, 12, 0, tzinfo=UTC)
    task.moved_at = anterior
    await board_session.commit()

    editada = await manager.update_task(
        board_session,
        task.id,
        TaskUpdate(
            title="Cartão revisado",
            description="Nova descrição",
            assignee_id=board_user.id,
            priority=TaskPriority.HIGH,
            due_date=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
        ),
        user_id=board_user.id,
    )
    assert as_utc(editada.moved_at) == anterior

    mesma_coluna = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=atual.id), user_id=board_user.id
    )
    assert as_utc(mesma_coluna.moved_at) == anterior

    movida = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=destino.id), user_id=board_user.id
    )
    assert as_utc(movida.moved_at) > anterior


async def _criar_usuario(board_session: AsyncSession, email: str) -> User:
    user = User(
        email=email,
        hashed_password="hashed_dummy_password",
        nome=email.split("@")[0],
        is_active=True,
        is_superuser=False,
    )
    board_session.add(user)
    await board_session.commit()
    await board_session.refresh(user)
    return user


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "source_status",
    [
        BoardColumnStatus.BACKLOG,
        BoardColumnStatus.REFINEMENT,
        BoardColumnStatus.TODO,
    ],
)
async def test_mover_da_pre_trabalho_para_em_andamento_atribui_quem_moveu(
    board_session: AsyncSession, board_user: User, source_status: BoardColumnStatus
):
    manager = BoardManager()
    membro = await _criar_usuario(board_session, f"{source_status.value}@example.com")
    board = await manager.create(
        board_session, BoardCreate(title="Auto-assign"), owner_id=board_user.id
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=membro.id, role=BoardRole.MEMBER)
    )
    origem = coluna_por_status(board.columns, source_status)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=origem.id, title="Puxar trabalho"),
        user_id=board_user.id,
    )
    assert task.assignee_id is None

    movida = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=destino.id), user_id=membro.id
    )

    assert movida.assignee_id == membro.id
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert "Responsável definido automaticamente" in (logs[0].changes or "")
    atividade = await manager.list_task_activity(board_session, task.id, limit=20)
    assert "Responsável definido automaticamente" in atividade.items[0].description
    assert atividade.items[0].actor is not None
    assert atividade.items[0].actor.id == membro.id


@pytest.mark.asyncio
async def test_mover_para_em_andamento_mantem_responsavel_existente(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    responsavel = await _criar_usuario(board_session, "responsavel@example.com")
    quem_move = await _criar_usuario(board_session, "quem-move@example.com")
    board = await manager.create(
        board_session, BoardCreate(title="Responsável existente"), owner_id=board_user.id
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=responsavel.id, role=BoardRole.MEMBER)
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=quem_move.id, role=BoardRole.MEMBER)
    )
    origem = coluna_por_status(board.columns, BoardColumnStatus.TODO)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=origem.id, title="Já atribuída", assignee_id=responsavel.id),
        user_id=board_user.id,
    )

    movida = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=destino.id), user_id=quem_move.id
    )

    assert movida.assignee_id == responsavel.id
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert "Responsável definido automaticamente" not in (logs[0].changes or "")


@pytest.mark.asyncio
async def test_responsavel_explicito_no_patch_prevalece_sobre_auto_assign(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    responsavel = await _criar_usuario(board_session, "explicito@example.com")
    quem_move = await _criar_usuario(board_session, "movedor@example.com")
    board = await manager.create(
        board_session, BoardCreate(title="Responsável explícito"), owner_id=board_user.id
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=responsavel.id, role=BoardRole.MEMBER)
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=quem_move.id, role=BoardRole.MEMBER)
    )
    origem = coluna_por_status(board.columns, BoardColumnStatus.BACKLOG)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task = await manager.create_task(
        board_session,
        TaskCreate(column_id=origem.id, title="Atribuir junto"),
        user_id=board_user.id,
    )

    movida = await manager.update_task(
        board_session,
        task.id,
        TaskUpdate(column_id=destino.id, assignee_id=responsavel.id),
        user_id=quem_move.id,
    )

    assert movida.assignee_id == responsavel.id
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert "Responsável definido automaticamente" not in (logs[0].changes or "")


@pytest.mark.asyncio
async def test_auto_assign_nao_atribui_a_viewer_nem_a_conta_de_fora(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    viewer = await _criar_usuario(board_session, "viewer@example.com")
    forasteiro = await _criar_usuario(board_session, "forasteiro@example.com")
    board = await manager.create(
        board_session, BoardCreate(title="Permissões"), owner_id=board_user.id
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=viewer.id, role=BoardRole.VIEWER)
    )
    origem = coluna_por_status(board.columns, BoardColumnStatus.TODO)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task_viewer = await manager.create_task(
        board_session, TaskCreate(column_id=origem.id, title="Do viewer"), user_id=board_user.id
    )
    task_forasteiro = await manager.create_task(
        board_session,
        TaskCreate(column_id=origem.id, title="Do forasteiro"),
        user_id=board_user.id,
    )

    movida_viewer = await manager.update_task(
        board_session, task_viewer.id, TaskUpdate(column_id=destino.id), user_id=viewer.id
    )
    movida_forasteiro = await manager.update_task(
        board_session, task_forasteiro.id, TaskUpdate(column_id=destino.id), user_id=forasteiro.id
    )

    assert movida_viewer.assignee_id is None
    assert movida_forasteiro.assignee_id is None
    logs = await manager.list_task_audit_logs(board_session, task_viewer.id)
    assert "Responsável definido automaticamente" not in (logs[0].changes or "")


@pytest.mark.asyncio
async def test_auto_assign_nao_atribui_a_superusuario_sem_vinculo(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    superusuario = await _criar_usuario(board_session, "superusuario@example.com")
    superusuario.is_superuser = True
    await board_session.commit()
    board = await manager.create(
        board_session, BoardCreate(title="Superusuário externo"), owner_id=board_user.id
    )
    origem = coluna_por_status(board.columns, BoardColumnStatus.TODO)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task = await manager.create_task(
        board_session, TaskCreate(column_id=origem.id, title="Sem vínculo"), user_id=board_user.id
    )

    movida = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=destino.id), user_id=superusuario.id
    )

    assert movida.assignee_id is None
    logs = await manager.list_task_audit_logs(board_session, task.id)
    assert "Responsável definido automaticamente" not in (logs[0].changes or "")


@pytest.mark.asyncio
async def test_entrar_em_andamento_vindo_de_outra_coluna_nao_atribui(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    membro = await _criar_usuario(board_session, "fora-da-previa@example.com")
    board = await manager.create(
        board_session, BoardCreate(title="Fora da pré-trabalho"), owner_id=board_user.id
    )
    await manager.add_member(
        board_session, board.id, BoardMemberCreate(user_id=membro.id, role=BoardRole.MEMBER)
    )
    origem = coluna_por_status(board.columns, BoardColumnStatus.READY_FOR_TESTING)
    destino = coluna_por_status(board.columns, BoardColumnStatus.IN_PROGRESS)
    task = await manager.create_task(
        board_session, TaskCreate(column_id=origem.id, title="Voltar"), user_id=board_user.id
    )

    movida = await manager.update_task(
        board_session, task.id, TaskUpdate(column_id=destino.id), user_id=membro.id
    )

    assert movida.assignee_id is None


async def _criar_catalogo_de_tarefa(
    board_session: AsyncSession,
) -> tuple[InterestArea, list[Technology], Technology]:
    area = InterestArea(code="backend", name="Backend")
    aprovadas = [
        Technology(name="Python", normalized_name="python", status=CatalogStatus.APPROVED),
        Technology(name="Spring", normalized_name="spring", status=CatalogStatus.APPROVED),
        Technology(name="PostgreSQL", normalized_name="postgresql", status=CatalogStatus.APPROVED),
    ]
    pendente = Technology(
        name="Spring Cloud", normalized_name="spring cloud", status=CatalogStatus.PENDING
    )
    board_session.add_all([area, *aprovadas, pendente])
    await board_session.commit()
    return area, aprovadas, pendente


@pytest.mark.asyncio
async def test_tarefa_guarda_area_e_tecnologias_e_audita_alteracoes(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    area, tecnologias, _ = await _criar_catalogo_de_tarefa(board_session)
    python, spring, postgres = tecnologias
    board = await manager.create(
        board_session, BoardCreate(title="Classificação"), owner_id=board_user.id
    )
    coluna = coluna_por_status(board.columns, BoardColumnStatus.TODO)

    criada = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Integração",
            area_id=area.id,
            technology_ids=[python.id, spring.id, python.id],
        ),
        user_id=board_user.id,
    )

    assert criada.area_id == area.id
    assert [tecnologia.name for tecnologia in criada.technologies] == ["Python", "Spring"]
    vinculos = list(
        await board_session.scalars(
            select(TaskTechnology).where(TaskTechnology.task_id == criada.id)
        )
    )
    assert {vinculo.technology_id for vinculo in vinculos} == {python.id, spring.id}

    atualizada = await manager.update_task(
        board_session,
        criada.id,
        TaskUpdate(area_id=None, technology_ids=[postgres.id, postgres.id]),
        user_id=board_user.id,
    )

    assert atualizada.area_id is None
    assert [tecnologia.name for tecnologia in atualizada.technologies] == ["PostgreSQL"]
    logs = await manager.list_task_audit_logs(board_session, criada.id)
    assert logs[0].action == "UPDATED"
    assert "Alterado área de 'Backend' para vazio" in (logs[0].changes or "")
    assert "Alterado tecnologias de 'Python, Spring' para 'PostgreSQL'" in (logs[0].changes or "")

    preservada = await manager.update_task(
        board_session,
        criada.id,
        TaskUpdate(description="Mantém área e tecnologias"),
        user_id=board_user.id,
    )
    assert preservada.area_id is None
    assert [tecnologia.name for tecnologia in preservada.technologies] == ["PostgreSQL"]

    limpa = await manager.update_task(
        board_session,
        criada.id,
        TaskUpdate(technology_ids=[]),
        user_id=board_user.id,
    )
    assert limpa.technologies == []
    logs = await manager.list_task_audit_logs(board_session, criada.id)
    assert "Alterado tecnologias de 'PostgreSQL' para vazio" in (logs[0].changes or "")


@pytest.mark.asyncio
async def test_tarefa_recusa_area_inexistente_e_tecnologia_invalida(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    _, tecnologias, pendente = await _criar_catalogo_de_tarefa(board_session)
    board = await manager.create(
        board_session, BoardCreate(title="Validação"), owner_id=board_user.id
    )
    coluna = coluna_por_status(board.columns, BoardColumnStatus.TODO)

    with pytest.raises(UnprocessableEntityError, match="área selecionada não existe"):
        await manager.create_task(
            board_session,
            TaskCreate(column_id=coluna.id, title="Área inválida", area_id=uuid.uuid4()),
            user_id=board_user.id,
        )

    with pytest.raises(UnprocessableEntityError, match="tecnologias não existem"):
        await manager.create_task(
            board_session,
            TaskCreate(
                column_id=coluna.id, title="Tecnologia inválida", technology_ids=[uuid.uuid4()]
            ),
            user_id=board_user.id,
        )

    with pytest.raises(UnprocessableEntityError, match="não estão aprovadas"):
        await manager.create_task(
            board_session,
            TaskCreate(
                column_id=coluna.id, title="Tecnologia pendente", technology_ids=[pendente.id]
            ),
            user_id=board_user.id,
        )

    criada = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Válida",
            technology_ids=[tecnologias[0].id],
        ),
        user_id=board_user.id,
    )
    with pytest.raises(UnprocessableEntityError, match="não estão aprovadas"):
        await manager.update_task(
            board_session,
            criada.id,
            TaskUpdate(technology_ids=[pendente.id]),
            user_id=board_user.id,
        )
    assert [
        tecnologia.name
        for tecnologia in (await manager.get_task(board_session, criada.id)).technologies
    ] == ["Python"]


def test_schema_de_tarefa_deduplica_e_limita_tecnologias():
    from pydantic import ValidationError

    from backend.domains.boards.schemas import TaskCreate, TaskUpdate

    technology_id = uuid.uuid4()
    criada = TaskCreate(
        column_id=uuid.uuid4(),
        title="Duplicadas",
        technology_ids=[technology_id] * 12,
    )
    assert criada.technology_ids == [technology_id]

    dez = [uuid.uuid4() for _ in range(10)]
    assert TaskCreate(column_id=uuid.uuid4(), title="Dez", technology_ids=dez).technology_ids == dez

    with pytest.raises(ValidationError, match="10 tecnologias"):
        TaskCreate(
            column_id=uuid.uuid4(),
            title="Onze",
            technology_ids=[*dez, uuid.uuid4()],
        )

    with pytest.raises(ValidationError, match="tecnologias"):
        TaskUpdate(technology_ids=None)


@pytest.mark.asyncio
async def test_apagar_tarefa_remove_vinculos_de_tecnologias(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    _, tecnologias, _ = await _criar_catalogo_de_tarefa(board_session)
    board = await manager.create(
        board_session, BoardCreate(title="Exclusão"), owner_id=board_user.id
    )
    coluna = coluna_por_status(board.columns, BoardColumnStatus.TODO)
    criada = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Com tecnologia",
            technology_ids=[tecnologias[0].id],
        ),
        user_id=board_user.id,
    )

    await manager.delete_task(board_session, criada.id, user_id=board_user.id)

    assert list(await board_session.scalars(select(TaskTechnology))) == []


@pytest.mark.asyncio
async def test_catalogo_de_tecnologias_lista_por_status_com_paginacao(
    board_session: AsyncSession,
):
    manager = BoardManager()
    agora = datetime.now(UTC)
    pendente_antiga = Technology(
        name="Spring Cloud",
        normalized_name="spring cloud",
        status=CatalogStatus.PENDING,
        created_at=agora - timedelta(minutes=4),
    )
    pendente_nova = Technology(
        name="React Native",
        normalized_name="react native",
        status=CatalogStatus.PENDING,
        created_at=agora - timedelta(minutes=3),
    )
    aprovada = Technology(
        name="Spring",
        normalized_name="spring",
        status=CatalogStatus.APPROVED,
        created_at=agora - timedelta(minutes=2),
    )
    mesclada = Technology(
        id=uuid.uuid4(),
        name="Spring Antigo",
        normalized_name="spring antigo",
        status=CatalogStatus.MERGED,
        created_at=agora - timedelta(minutes=1),
    )
    mesclada.merged_into_id = aprovada.id
    board_session.add_all([pendente_antiga, pendente_nova, aprovada, mesclada])
    await board_session.commit()

    pendentes = await manager.list_technologies(board_session, CatalogStatus.PENDING, 100, 0)
    aprovadas = await manager.list_technologies(board_session, CatalogStatus.APPROVED, 100, 0)
    mescladas = await manager.list_technologies(board_session, CatalogStatus.MERGED, 100, 0)
    todas = await manager.list_technologies(board_session, None, 100, 0)
    paginadas = await manager.list_technologies(board_session, None, 2, 1)

    assert [item.id for item in pendentes] == [pendente_antiga.id, pendente_nova.id]
    assert [item.id for item in aprovadas] == [aprovada.id]
    assert [item.id for item in mescladas] == [mesclada.id]
    assert [item.id for item in todas] == [
        pendente_antiga.id,
        pendente_nova.id,
        aprovada.id,
        mesclada.id,
    ]
    assert [item.id for item in paginadas] == [pendente_nova.id, aprovada.id]


@pytest.mark.asyncio
async def test_catalogo_de_tecnologias_aprova_registrando_revisao(board_session: AsyncSession):
    reviewer_id = uuid.uuid4()
    pendente = Technology(name="FastAPI", normalized_name="fastapi", status=CatalogStatus.PENDING)
    board_session.add(pendente)
    await board_session.commit()

    aprovada = await BoardManager().approve_technology(board_session, pendente.id, reviewer_id)

    assert aprovada.status == CatalogStatus.APPROVED
    assert aprovada.reviewed_by_id == reviewer_id
    assert aprovada.reviewed_at is not None

    with pytest.raises(ConflictError, match="não está pendente"):
        await BoardManager().approve_technology(board_session, pendente.id, reviewer_id)
    with pytest.raises(NotFoundError, match="Tecnologia não encontrada"):
        await BoardManager().approve_technology(board_session, uuid.uuid4(), reviewer_id)


@pytest.mark.asyncio
async def test_mesclagem_de_tecnologias_transfere_deduplica_e_preserva_indice(
    board_session: AsyncSession, board_user: User
):
    manager = BoardManager()
    origem = Technology(name="Java", normalized_name="java", status=CatalogStatus.APPROVED)
    destino = Technology(
        name="JavaScript", normalized_name="javascript", status=CatalogStatus.APPROVED
    )
    outra = Technology(
        name="TypeScript", normalized_name="typescript", status=CatalogStatus.APPROVED
    )
    board_session.add_all([origem, destino, outra])
    await board_session.commit()
    board = await manager.create(
        board_session, BoardCreate(title="Catálogo de tecnologias"), owner_id=board_user.id
    )
    coluna = coluna_por_status(board.columns, BoardColumnStatus.TODO)
    tarefa_so_origem = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Só origem",
            technology_ids=[origem.id, outra.id],
        ),
        user_id=board_user.id,
    )
    tarefa_ambas = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Origem e destino",
            technology_ids=[origem.id, destino.id],
        ),
        user_id=board_user.id,
    )
    tarefa_so_destino = await manager.create_task(
        board_session,
        TaskCreate(
            column_id=coluna.id,
            title="Só destino",
            technology_ids=[destino.id],
        ),
        user_id=board_user.id,
    )
    reviewer_id = uuid.uuid4()

    mesclada = await manager.merge_technology(board_session, origem.id, destino.id, reviewer_id)

    assert mesclada.status == CatalogStatus.MERGED
    assert mesclada.merged_into_id == destino.id
    assert mesclada.reviewed_by_id == reviewer_id
    assert mesclada.reviewed_at is not None

    vinculos = list(await board_session.scalars(select(TaskTechnology)))
    por_tarefa: dict[uuid.UUID, set[uuid.UUID]] = {}
    for vinculo in vinculos:
        por_tarefa.setdefault(vinculo.task_id, set()).add(vinculo.technology_id)
    assert por_tarefa[tarefa_so_origem.id] == {destino.id, outra.id}
    assert por_tarefa[tarefa_ambas.id] == {destino.id}
    assert por_tarefa[tarefa_so_destino.id] == {destino.id}
    assert all(vinculo.technology_id != origem.id for vinculo in vinculos)
    assert len(vinculos) == 4

    recarregada_so_origem = await manager.get_task(board_session, tarefa_so_origem.id)
    recarregada_ambas = await manager.get_task(board_session, tarefa_ambas.id)
    assert sorted(tecnologia.name for tecnologia in recarregada_so_origem.technologies) == [
        "JavaScript",
        "TypeScript",
    ]
    assert [tecnologia.name for tecnologia in recarregada_ambas.technologies] == ["JavaScript"]

    buscadas = await manager.search_technologies(board_session, "java", 10)
    assert [tecnologia.id for tecnologia in buscadas] == [destino.id]
    assert any(
        tuple(coluna.name for coluna in indice.columns) == ("technology_id",)
        for indice in TaskTechnology.__table__.indexes
    )


@pytest.mark.asyncio
async def test_mesclagem_de_tecnologias_recusa_casos_invalidos(board_session: AsyncSession):
    manager = BoardManager()
    reviewer_id = uuid.uuid4()
    origem = Technology(name="React", normalized_name="react", status=CatalogStatus.APPROVED)
    destino = Technology(name="ReactJS", normalized_name="reactjs", status=CatalogStatus.APPROVED)
    pendente = Technology(name="Redux", normalized_name="redux", status=CatalogStatus.PENDING)
    board_session.add_all([origem, destino, pendente])
    await board_session.flush()
    ja_mesclada = Technology(
        name="React Legado",
        normalized_name="react legado",
        status=CatalogStatus.MERGED,
        merged_into_id=destino.id,
    )
    board_session.add(ja_mesclada)
    await board_session.commit()

    with pytest.raises(ConflictError, match="não pode ser mesclada nela mesma"):
        await manager.merge_technology(board_session, origem.id, origem.id, reviewer_id)
    with pytest.raises(NotFoundError, match="origem ou destino não encontrada"):
        await manager.merge_technology(board_session, uuid.uuid4(), destino.id, reviewer_id)
    with pytest.raises(NotFoundError, match="origem ou destino não encontrada"):
        await manager.merge_technology(board_session, origem.id, uuid.uuid4(), reviewer_id)
    with pytest.raises(ConflictError, match="já foi mesclada"):
        await manager.merge_technology(board_session, ja_mesclada.id, destino.id, reviewer_id)
    with pytest.raises(ConflictError, match="destino deve estar aprovada"):
        await manager.merge_technology(board_session, origem.id, pendente.id, reviewer_id)
