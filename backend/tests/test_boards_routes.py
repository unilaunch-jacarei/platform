import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from board_helpers import coluna_por_status
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import Task, TaskTechnology, Technology
from backend.domains.boards.schemas import (
    BoardColumnCreate,
    BoardColumnUpdate,
    BoardCreate,
    BoardUpdate,
    TaskCreate,
    TaskUpdate,
)
from backend.domains.leads.models import CatalogStatus, InterestArea
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app


@pytest_asyncio.fixture
async def board_client():
    limiter.reset()
    settings = Settings(
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
    )
    engine = create_async_engine(settings.async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    app = create_app()

    async def override_get_db():
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.board_session_factory = factory
        yield client
    await engine.dispose()


async def get_superuser_token(client: AsyncClient) -> str:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin@example.com",
            "password": "SuperSecretPassword123!",
            "nome": "Super Admin",
        },
    )
    async with client.board_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "admin@example.com"))
        user.is_superuser = True
        await session.commit()
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": "admin@example.com", "password": "SuperSecretPassword123!"},
    )
    return login.json()["access_token"]


async def get_regular_user_token(client: AsyncClient) -> str:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "regular@example.com",
            "password": "RegularUserPassword123!",
            "nome": "Regular User",
        },
    )
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": "regular@example.com", "password": "RegularUserPassword123!"},
    )
    return login.json()["access_token"]


async def register_user_token(client: AsyncClient, email: str) -> str:
    password = "RegularUserPassword123!"
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "nome": email.split("@")[0],
        },
    )
    assert response.status_code == 201
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": password},
    )
    return login.json()["access_token"]


async def add_board_member(
    client: AsyncClient,
    board_id: str,
    owner_headers: dict[str, str],
    email: str,
    role: str,
) -> User:
    await register_user_token(client, email)
    async with client.board_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(user.id), "role": role},
    )
    assert response.status_code == 201, response.text
    return user


@pytest.mark.asyncio
async def test_boards_unauthenticated_and_forbidden_access(board_client: AsyncClient):
    # Unauthenticated
    res = await board_client.get("/api/v1/boards")
    assert res.status_code == 401

    res = await board_client.post("/api/v1/boards", json={"title": "Test"})
    assert res.status_code == 401

    # Regular user (non-superuser) sees only boards they can access
    reg_token = await get_regular_user_token(board_client)
    headers = {"Authorization": f"Bearer {reg_token}"}
    res = await board_client.get("/api/v1/boards", headers=headers)
    assert res.status_code == 200
    assert res.json() == []


@pytest.mark.asyncio
async def test_boards_list_filters_by_membership(board_client: AsyncClient):
    first_token = await register_user_token(board_client, "first-list@example.com")
    second_token = await register_user_token(board_client, "second-list@example.com")
    first_headers = {"Authorization": f"Bearer {first_token}"}
    second_headers = {"Authorization": f"Bearer {second_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=first_headers, json={"title": "First user board"}
    )
    assert board_response.status_code == 201
    board_id = board_response.json()["id"]

    first_list = await board_client.get("/api/v1/boards", headers=first_headers)
    assert [board["id"] for board in first_list.json()] == [board_id]

    second_list = await board_client.get("/api/v1/boards", headers=second_headers)
    assert second_list.json() == []


@pytest.mark.asyncio
async def test_boards_crud_routes(board_client: AsyncClient):
    token = await get_superuser_token(board_client)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create Board
    create_res = await board_client.post(
        "/api/v1/boards",
        headers=headers,
        json={"title": "  Engineering   Board  ", "description": "  Core   tasks  "},
    )
    assert create_res.status_code == 201
    board_data = create_res.json()
    board_id = board_data["id"]
    assert board_data["title"] == "Engineering Board"
    assert board_data["description"] == "Core tasks"
    assert len(board_data["columns"]) == 7
    assert [(c["name"], c["status"], c["position"]) for c in board_data["columns"]] == [
        ("Backlog", "backlog", 0),
        ("Em refinamento", "refinement", 1),
        ("A Fazer", "todo", 2),
        ("Em andamento", "in_progress", 3),
        ("Pronto pra testes", "ready_for_testing", 4),
        ("Em teste", "testing", 5),
        ("Concluído", "done", 6),
    ]
    assert "owner_id" in board_data

    # Extra forbidden field validation
    extra_field_res = await board_client.post(
        "/api/v1/boards",
        headers=headers,
        json={"title": "Test", "extra": "not_allowed"},
    )
    assert extra_field_res.status_code == 422

    # 2. List Boards
    list_res = await board_client.get("/api/v1/boards", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["id"] == board_id
    assert [c["status"] for c in list_res.json()[0]["columns"]] == [
        "backlog",
        "refinement",
        "todo",
        "in_progress",
        "ready_for_testing",
        "testing",
        "done",
    ]

    # 3. Get Board
    get_res = await board_client.get(f"/api/v1/boards/{board_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == board_id

    get_missing = await board_client.get(f"/api/v1/boards/{uuid.uuid4()}", headers=headers)
    assert get_missing.status_code == 404

    # 4. Update Board
    update_res = await board_client.patch(
        f"/api/v1/boards/{board_id}",
        headers=headers,
        json={"title": "  Updated   Engineering  "},
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "Updated Engineering"

    update_missing = await board_client.patch(
        f"/api/v1/boards/{uuid.uuid4()}",
        headers=headers,
        json={"title": "Not Found"},
    )
    assert update_missing.status_code == 404

    # 5. Delete Board
    del_res = await board_client.delete(f"/api/v1/boards/{board_id}", headers=headers)
    assert del_res.status_code == 204

    del_missing = await board_client.delete(f"/api/v1/boards/{uuid.uuid4()}", headers=headers)
    assert del_missing.status_code == 404


@pytest.mark.asyncio
async def test_board_column_status_accepts_seven_values_and_rejects_review(
    board_client: AsyncClient,
):
    token = await get_superuser_token(board_client)
    headers = {"Authorization": f"Bearer {token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Fluxo de status"}
    )
    assert board_response.status_code == 201
    board_id = board_response.json()["id"]

    created_column = await board_client.post(
        "/api/v1/boards/columns",
        headers=headers,
        json={"board_id": board_id, "name": "Personalizada", "status": "todo", "position": 7},
    )
    assert created_column.status_code == 201
    assert created_column.json()["status"] == "todo"
    column_id = created_column.json()["id"]

    for status in (
        "backlog",
        "refinement",
        "todo",
        "in_progress",
        "ready_for_testing",
        "testing",
        "done",
    ):
        response = await board_client.patch(
            f"/api/v1/boards/columns/{column_id}",
            headers=headers,
            json={"status": status},
        )
        assert response.status_code == 200, (status, response.text)
        assert response.json()["status"] == status

    rejected = await board_client.patch(
        f"/api/v1/boards/columns/{column_id}",
        headers=headers,
        json={"status": "review"},
    )
    assert rejected.status_code == 422


@pytest.mark.asyncio
async def test_columns_and_tasks_crud_routes(board_client: AsyncClient):
    token = await get_superuser_token(board_client)
    headers = {"Authorization": f"Bearer {token}"}

    # Create parent board
    b_res = await board_client.post(
        "/api/v1/boards",
        headers=headers,
        json={"title": "Product Roadmap"},
    )
    board_id = b_res.json()["id"]

    # 1. Create Column
    col_res = await board_client.post(
        "/api/v1/boards/columns",
        headers=headers,
        json={"board_id": board_id, "name": "  In   Progress  ", "position": 1},
    )
    assert col_res.status_code == 201
    col_data = col_res.json()
    column_id = col_data["id"]
    assert col_data["name"] == "In Progress"
    assert col_data["position"] == 1
    assert col_data["tasks"] == []

    # Create Column for non-existent board -> 404
    col_missing_board = await board_client.post(
        "/api/v1/boards/columns",
        headers=headers,
        json={"board_id": str(uuid.uuid4()), "name": "Orphan Col"},
    )
    assert col_missing_board.status_code == 404

    # 2. Update Column
    update_col_res = await board_client.patch(
        f"/api/v1/boards/columns/{column_id}",
        headers=headers,
        json={"name": "Doing", "position": 2},
    )
    assert update_col_res.status_code == 200
    assert update_col_res.json()["name"] == "Doing"
    assert update_col_res.json()["position"] == 2

    # Update non-existent column -> 404
    update_missing_col = await board_client.patch(
        f"/api/v1/boards/columns/{uuid.uuid4()}",
        headers=headers,
        json={"name": "Ghost"},
    )
    assert update_missing_col.status_code == 404

    # Create second column for moving tasks
    col2_res = await board_client.post(
        "/api/v1/boards/columns",
        headers=headers,
        json={"board_id": board_id, "name": "Done", "position": 3},
    )
    col2_id = col2_res.json()["id"]

    # 3. Create Task
    task_res = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": column_id,
            "title": "  Setup   CI/CD  ",
            "description": "Configure GitHub Actions",
            "priority": "high",
            "position": 0,
        },
    )
    assert task_res.status_code == 201
    task_data = task_res.json()
    task_id = task_data["id"]
    assert task_data["title"] == "Setup CI/CD"
    assert task_data["description"] == "Configure GitHub Actions"
    assert task_data["priority"] == "high"

    # Create task with invalid priority -> 422
    task_invalid_priority = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column_id, "title": "Test", "priority": "super_urgent"},
    )
    assert task_invalid_priority.status_code == 422

    # Create task for non-existent column -> 404
    task_missing_col = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": str(uuid.uuid4()), "title": "Orphan"},
    )
    assert task_missing_col.status_code == 404

    # 4. Update Task (move to col2 and update title)
    update_task_res = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"column_id": col2_id, "title": "Setup CI/CD (Finished)", "priority": "urgent"},
    )
    assert update_task_res.status_code == 200
    assert update_task_res.json()["column_id"] == col2_id
    assert update_task_res.json()["title"] == "Setup CI/CD (Finished)"
    assert update_task_res.json()["priority"] == "urgent"

    # Update task with non-existent target column -> 404
    update_task_bad_col = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"column_id": str(uuid.uuid4())},
    )
    assert update_task_bad_col.status_code == 404

    # Update non-existent task -> 404
    update_missing_task = await board_client.patch(
        f"/api/v1/boards/tasks/{uuid.uuid4()}",
        headers=headers,
        json={"title": "Ghost"},
    )
    assert update_missing_task.status_code == 404

    # Verify board eager loading shows columns and tasks
    board_full = await board_client.get(f"/api/v1/boards/{board_id}", headers=headers)
    assert board_full.status_code == 200
    assert len(board_full.json()["columns"]) == 9

    # 5. Delete Task
    del_task_res = await board_client.delete(f"/api/v1/boards/tasks/{task_id}", headers=headers)
    assert del_task_res.status_code == 204

    del_missing_task = await board_client.delete(
        f"/api/v1/boards/tasks/{uuid.uuid4()}", headers=headers
    )
    assert del_missing_task.status_code == 404

    # 6. Delete Column
    del_col_res = await board_client.delete(f"/api/v1/boards/columns/{column_id}", headers=headers)
    assert del_col_res.status_code == 204

    del_missing_col = await board_client.delete(
        f"/api/v1/boards/columns/{uuid.uuid4()}", headers=headers
    )
    assert del_missing_col.status_code == 404


@pytest.mark.asyncio
async def test_task_authorization_allows_viewing_audit_but_not_mutations(board_client: AsyncClient):
    owner_token = await register_user_token(board_client, "owner@example.com")
    viewer_token = await register_user_token(board_client, "viewer@example.com")
    outsider_token = await register_user_token(board_client, "outsider@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    outsider_headers = {"Authorization": f"Bearer {outsider_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": "Access controlled board"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]
    column_id = board["columns"][0]["id"]

    async with board_client.board_session_factory() as session:
        viewer = await session.scalar(select(User).where(User.email == "viewer@example.com"))
    add_viewer_response = await board_client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(viewer.id), "role": "viewer"},
    )
    assert add_viewer_response.status_code == 201

    task_response = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": column_id, "title": "Protected task"},
    )
    assert task_response.status_code == 201
    task_id = task_response.json()["id"]

    assert (
        await board_client.post(
            "/api/v1/boards/tasks",
            headers=viewer_headers,
            json={"column_id": column_id, "title": "Viewer task"},
        )
    ).status_code == 403
    assert (
        await board_client.patch(
            f"/api/v1/boards/tasks/{task_id}",
            headers=viewer_headers,
            json={"title": "Viewer edit"},
        )
    ).status_code == 403
    assert (
        await board_client.delete(f"/api/v1/boards/tasks/{task_id}", headers=viewer_headers)
    ).status_code == 403

    viewer_audit_response = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}/audit", headers=viewer_headers
    )
    assert viewer_audit_response.status_code == 200
    assert viewer_audit_response.json()[0]["action"] == "CREATED"

    assert (
        await board_client.get(f"/api/v1/boards/tasks/{task_id}/audit", headers=outsider_headers)
    ).status_code == 404
    assert (
        await board_client.patch(
            f"/api/v1/boards/tasks/{task_id}",
            headers=outsider_headers,
            json={"title": "Outsider edit"},
        )
    ).status_code == 404


@pytest.mark.asyncio
async def test_task_movement_creates_audit_log_and_cannot_cross_boards(board_client: AsyncClient):
    owner_token = await register_user_token(board_client, "movement-owner@example.com")
    headers = {"Authorization": f"Bearer {owner_token}"}
    first_board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "First board"}
    )
    assert first_board_response.status_code == 201
    first_board = first_board_response.json()
    source_column_id = coluna_por_status(first_board["columns"], "backlog")["id"]
    target_column_id = coluna_por_status(first_board["columns"], "in_progress")["id"]

    task_response = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": source_column_id, "title": "Move me"},
    )
    assert task_response.status_code == 201
    task_id = task_response.json()["id"]

    move_response = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"column_id": target_column_id, "position": 1},
    )
    assert move_response.status_code == 200
    assert move_response.json()["column_id"] == target_column_id
    assert move_response.json()["position"] == 1

    audit_response = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}/audit", headers=headers
    )
    assert audit_response.status_code == 200
    audit_logs = audit_response.json()
    assert [log["action"] for log in audit_logs] == ["UPDATED", "CREATED"]
    assert "Movida para coluna Em andamento" in audit_logs[0]["changes"]
    assert audit_logs[0]["user_id"] == first_board["owner_id"]

    second_board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Second board"}
    )
    assert second_board_response.status_code == 201
    other_board_column_id = second_board_response.json()["columns"][0]["id"]
    cross_board_response = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"column_id": other_board_column_id},
    )
    assert cross_board_response.status_code == 409

    board_response = await board_client.get(f"/api/v1/boards/{first_board['id']}", headers=headers)
    moved_task = next(
        task
        for column in board_response.json()["columns"]
        if column["id"] == target_column_id
        for task in column["tasks"]
        if task["id"] == task_id
    )
    assert moved_task["column_id"] == target_column_id


@pytest.mark.asyncio
async def test_task_detail_route_returns_column_assignee_and_completion(
    board_client: AsyncClient,
):
    owner_token = await register_user_token(board_client, "detail-owner@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": "Detalhe"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]
    backlog_column = coluna_por_status(board["columns"], "todo")
    done_column = coluna_por_status(board["columns"], "done")

    await register_user_token(board_client, "detail-member@example.com")
    async with board_client.board_session_factory() as session:
        member = await session.scalar(select(User).where(User.email == "detail-member@example.com"))
    added = await board_client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(member.id), "role": "member"},
    )
    assert added.status_code == 201

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": done_column["id"],
            "title": "Entregar o detalhe",
            "description": "Abrir o cartão e ler.",
            "assignee_id": str(member.id),
            "priority": "urgent",
            "due_date": "2026-12-20T12:00:00Z",
            "position": 2,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    response = await board_client.get(f"/api/v1/boards/tasks/{task_id}", headers=owner_headers)
    assert response.status_code == 200
    detail = response.json()
    assert detail["id"] == task_id
    assert detail["title"] == "Entregar o detalhe"
    assert detail["description"] == "Abrir o cartão e ler."
    assert detail["column"] == {"id": done_column["id"], "name": "Concluído", "status": "done"}
    assert detail["assignee"] == {
        "id": str(member.id),
        "nome": "detail-member",
        "email": "detail-member@example.com",
        "imagem": None,
    }
    assert detail["priority"] == "urgent"
    assert detail["due_date"].startswith("2026-12-20")
    assert detail["position"] == 2
    assert detail["completed_at"] is not None
    assert detail["created_at"]
    assert detail["updated_at"]

    loose = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": backlog_column["id"], "title": "Sem responsável"},
    )
    assert loose.status_code == 201
    loose_response = await board_client.get(
        f"/api/v1/boards/tasks/{loose.json()['id']}", headers=owner_headers
    )
    assert loose_response.status_code == 200
    assert loose_response.json()["assignee"] is None
    assert loose_response.json()["completed_at"] is None
    assert loose_response.json()["column"] == {
        "id": backlog_column["id"],
        "name": "A Fazer",
        "status": "todo",
    }


@pytest.mark.asyncio
async def test_task_detail_route_requires_board_access(board_client: AsyncClient):
    owner_token = await register_user_token(board_client, "detail-access-owner@example.com")
    viewer_token = await register_user_token(board_client, "detail-access-viewer@example.com")
    outsider_token = await register_user_token(board_client, "detail-access-outsider@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    outsider_headers = {"Authorization": f"Bearer {outsider_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": "Acesso ao detalhe"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]

    async with board_client.board_session_factory() as session:
        viewer = await session.scalar(
            select(User).where(User.email == "detail-access-viewer@example.com")
        )
    added = await board_client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(viewer.id), "role": "viewer"},
    )
    assert added.status_code == 201

    task_response = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": board["columns"][0]["id"], "title": "Leitura liberada"},
    )
    assert task_response.status_code == 201
    task_id = task_response.json()["id"]
    detail_url = f"/api/v1/boards/tasks/{task_id}"

    assert (await board_client.get(detail_url)).status_code == 401

    viewer_response = await board_client.get(detail_url, headers=viewer_headers)
    assert viewer_response.status_code == 200
    assert viewer_response.json()["title"] == "Leitura liberada"

    assert (await board_client.get(detail_url, headers=outsider_headers)).status_code == 404
    assert (
        await board_client.get(f"/api/v1/boards/tasks/{uuid.uuid4()}", headers=owner_headers)
    ).status_code == 404


def test_boards_schemas_validators():
    # BoardCreate / BoardUpdate text validators with non-string / None
    assert BoardCreate.normalize_text(None) is None
    assert BoardCreate.normalize_text(123) == 123
    assert BoardCreate.normalize_text("   hello   world   ") == "hello world"

    assert BoardUpdate.normalize_text(None) is None
    assert BoardUpdate.normalize_text(456) == 456
    assert BoardUpdate.normalize_text("  trimmed   text  ") == "trimmed text"

    # BoardColumnCreate / BoardColumnUpdate name validators
    assert BoardColumnCreate.normalize_name(123) == 123
    assert BoardColumnCreate.normalize_name("  Col   Name  ") == "Col Name"

    assert BoardColumnUpdate.normalize_name(None) is None
    assert BoardColumnUpdate.normalize_name(456) == 456
    assert BoardColumnUpdate.normalize_name("  Updated   Col  ") == "Updated Col"

    # TaskCreate / TaskUpdate validators
    assert TaskCreate.normalize_text(None) is None
    assert TaskCreate.normalize_text(123) == 123
    assert TaskCreate.normalize_text("  Task   Title  ") == "Task Title"

    assert TaskUpdate.normalize_text(None) is None
    assert TaskUpdate.normalize_text(456) == 456
    assert TaskUpdate.normalize_text("  Updated   Title  ") == "Updated Title"


@pytest.mark.asyncio
async def test_task_update_accepts_partial_fields_and_clears_optional_values(
    board_client: AsyncClient,
):
    owner_token = await register_user_token(board_client, "partial-owner@example.com")
    headers = {"Authorization": f"Bearer {owner_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Edição parcial"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    column_id = board["columns"][0]["id"]
    member = await add_board_member(
        board_client, board["id"], headers, "partial-member@example.com", "member"
    )

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": column_id,
            "title": "Rascunho",
            "description": "Contexto original",
            "assignee_id": str(member.id),
            "priority": "high",
            "due_date": "2026-12-20T12:00:00Z",
            "position": 1,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    task_url = f"/api/v1/boards/tasks/{task_id}"

    partial = await board_client.patch(task_url, headers=headers, json={"title": "Só o título"})
    assert partial.status_code == 200, partial.text
    partial_body = partial.json()
    assert partial_body["title"] == "Só o título"
    assert partial_body["description"] == "Contexto original"
    assert partial_body["assignee_id"] == str(member.id)
    assert partial_body["priority"] == "high"
    assert partial_body["due_date"].startswith("2026-12-20")
    assert partial_body["position"] == 1

    cleared = await board_client.patch(
        task_url,
        headers=headers,
        json={"description": None, "assignee_id": None, "due_date": None},
    )
    assert cleared.status_code == 200, cleared.text
    cleared_body = cleared.json()
    assert cleared_body["description"] is None
    assert cleared_body["assignee_id"] is None
    assert cleared_body["due_date"] is None
    assert cleared_body["title"] == "Só o título"
    assert cleared_body["priority"] == "high"

    mensagens = {
        "title": "título",
        "column_id": "coluna",
        "priority": "prioridade",
        "position": "posição",
    }
    for field, trecho in mensagens.items():
        response = await board_client.patch(task_url, headers=headers, json={field: None})
        assert response.status_code == 422, (field, response.text)
        assert trecho in response.text.lower()

    detail = await board_client.get(task_url, headers=headers)
    assert detail.status_code == 200
    assert detail.json()["title"] == "Só o título"
    assert detail.json()["priority"] == "high"
    assert detail.json()["column_id"] == column_id


@pytest.mark.asyncio
async def test_task_update_by_member_records_each_field_in_audit(board_client: AsyncClient):
    owner_token = await register_user_token(board_client, "audit-owner@example.com")
    headers = {"Authorization": f"Bearer {owner_token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Auditoria da edição"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    backlog_column_id = coluna_por_status(board["columns"], "todo")["id"]
    target_column_id = coluna_por_status(board["columns"], "in_progress")["id"]
    member = await add_board_member(
        board_client, board["id"], headers, "audit-member@example.com", "member"
    )
    await add_board_member(board_client, board["id"], headers, "audit-viewer@example.com", "viewer")
    member_headers = {
        "Authorization": f"Bearer {await login_token(board_client, 'audit-member@example.com')}"
    }
    viewer_headers = {
        "Authorization": f"Bearer {await login_token(board_client, 'audit-viewer@example.com')}"
    }

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": backlog_column_id,
            "title": "Rascunho",
            "description": "Texto antigo",
            "priority": "low",
            "position": 0,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    task_url = f"/api/v1/boards/tasks/{task_id}"

    edited = await board_client.patch(
        task_url,
        headers=member_headers,
        json={
            "title": "Plano revisado",
            "description": "Texto novo",
            "assignee_id": str(member.id),
            "priority": "urgent",
            "due_date": "2026-12-20T12:00:00Z",
            "column_id": target_column_id,
            "position": 3,
        },
    )
    assert edited.status_code == 200, edited.text
    edited_body = edited.json()
    assert edited_body["title"] == "Plano revisado"
    assert edited_body["column_id"] == target_column_id
    assert edited_body["assignee_id"] == str(member.id)
    assert edited_body["priority"] == "urgent"

    audit = await board_client.get(f"{task_url}/audit", headers=viewer_headers)
    assert audit.status_code == 200
    latest = audit.json()[0]
    assert latest["action"] == "UPDATED"
    assert latest["user_id"] == str(member.id)
    assert "Movida para coluna Em andamento" in latest["changes"]
    assert "título de 'Rascunho' para 'Plano revisado'" in latest["changes"]
    assert "descrição de 'Texto antigo' para 'Texto novo'" in latest["changes"]
    assert "prioridade de 'Baixa' para 'Urgente'" in latest["changes"]
    assert "responsável de vazio para 'audit-member'" in latest["changes"]
    assert "prazo de vazio para '2026-12-20'" in latest["changes"]
    assert "posição de '0' para '3'" in latest["changes"]
    assert "column_id" not in latest["changes"]

    assert (await board_client.get(task_url, headers=viewer_headers)).status_code == 200
    viewer_patch = await board_client.patch(
        task_url, headers=viewer_headers, json={"title": "Tentativa do leitor"}
    )
    assert viewer_patch.status_code == 403
    assert viewer_patch.json()["detail"] == (
        "Você não possui permissão suficiente para esta operação"
    )


async def login_token(client: AsyncClient, email: str) -> str:
    password = "RegularUserPassword123!"
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": password},
    )
    return login.json()["access_token"]


def test_task_description_normalizer_preserves_line_breaks():
    created = TaskCreate(
        column_id=uuid.uuid4(),
        title="  Tarefa   com   espaços  ",
        description="\n\nPrimeira linha\n\n- item 1\n- item 2\n\n",
    )
    assert created.title == "Tarefa com espaços"
    assert created.description == "Primeira linha\n\n- item 1\n- item 2"

    updated = TaskUpdate(description="  citação\n\n> combinado  ")
    assert updated.description == "citação\n\n> combinado"

    assert TaskUpdate(description=None).description is None
    assert TaskCreate(column_id=uuid.uuid4(), title="Vazia", description="   ").description == ""


@pytest.mark.asyncio
async def test_task_description_route_preserves_markdown_and_renders_safely(
    board_client: AsyncClient,
):
    token = await register_user_token(board_client, "markdown-owner@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    board = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Markdown na tarefa"}
    )
    assert board.status_code == 201
    column_id = board.json()["columns"][0]["id"]

    description = (
        "  **Contexto** com *ênfase*\n\n"
        "- item 1\n"
        "- item 2\n\n"
        "`código` e [documentação](https://example.com/docs)\n\n"
        "> combinado\n\n"
        "<script>alert('xss')</script>"
    )
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column_id, "title": "Com markdown", "description": description},
    )
    assert created.status_code == 201, created.text

    detail = await board_client.get(f"/api/v1/boards/tasks/{created.json()['id']}", headers=headers)
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["description"] == description.strip()

    rendered = detail_body["description_html"]
    assert "<strong>Contexto</strong>" in rendered
    assert "<ul>" in rendered
    assert "<code>código</code>" in rendered
    assert "<blockquote>" in rendered
    assert '<a href="https://example.com/docs"' in rendered
    assert 'rel="nofollow noopener noreferrer"' in rendered
    assert "<script" not in rendered
    assert "&lt;script&gt;" in rendered

    edited = await board_client.patch(
        f"/api/v1/boards/tasks/{created.json()['id']}",
        headers=headers,
        json={"description": "linha 1\nlinha 2"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["description"] == "linha 1\nlinha 2"


@pytest.mark.asyncio
async def test_task_description_refuses_more_than_20000_characters(board_client: AsyncClient):
    token = await register_user_token(board_client, "limit-owner@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    board = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Limite da descrição"}
    )
    assert board.status_code == 201
    column_id = board.json()["columns"][0]["id"]

    accepted = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column_id, "title": "No limite", "description": "a" * 20_000},
    )
    assert accepted.status_code == 201, accepted.text
    task_url = f"/api/v1/boards/tasks/{accepted.json()['id']}"

    rejected = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column_id, "title": "Acima do limite", "description": "a" * 20_001},
    )
    assert rejected.status_code == 422, rejected.text
    assert "20.000 caracteres" in rejected.text

    rejected_patch = await board_client.patch(
        task_url, headers=headers, json={"description": "a" * 20_001}
    )
    assert rejected_patch.status_code == 422, rejected_patch.text
    assert "20.000 caracteres" in rejected_patch.text


@pytest.mark.asyncio
async def test_descricao_legada_acima_do_limite_continua_legivel(board_client: AsyncClient):
    from backend.domains.boards.models import Task

    token = await register_user_token(board_client, "legacy-owner@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    board = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Descrição legada"}
    )
    assert board.status_code == 201
    column_id = board.json()["columns"][0]["id"]
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": column_id, "title": "Antes do limite"},
    )
    assert created.status_code == 201, created.text

    async with board_client.board_session_factory() as session:
        task = await session.get(Task, uuid.UUID(created.json()["id"]))
        task.description = "**antiga** " + "a" * 20_001
        await session.commit()

    response = await board_client.get(
        f"/api/v1/boards/tasks/{created.json()['id']}", headers=headers
    )
    assert response.status_code == 200, response.text
    assert "<strong>antiga</strong>" in response.json()["description_html"]


@pytest.mark.asyncio
async def test_markdown_preview_route_renders_sanitized_html(board_client: AsyncClient):
    assert (
        await board_client.post("/api/v1/markdown/preview", json={"text": "**oi**"})
    ).status_code == 401

    token = await register_user_token(board_client, "preview-user@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    preview = await board_client.post(
        "/api/v1/markdown/preview",
        headers=headers,
        json={"text": "**negrito**\n\n- item\n\n<img src=x onerror=alert(1)>"},
    )
    assert preview.status_code == 200, preview.text
    html = preview.json()["html"]
    assert "<strong>negrito</strong>" in html
    assert "<li>item</li>" in html
    assert "<img" not in html
    assert "&lt;img" in html

    empty = await board_client.post(
        "/api/v1/markdown/preview", headers=headers, json={"text": "   "}
    )
    assert empty.status_code == 200
    assert empty.json()["html"] is None

    too_long = await board_client.post(
        "/api/v1/markdown/preview", headers=headers, json={"text": "a" * 20_001}
    )
    assert too_long.status_code == 422, too_long.text
    assert "20.000 caracteres" in too_long.text


@pytest.mark.asyncio
async def test_ultima_movimentacao_aparece_no_quadro_e_no_detalhe_e_so_muda_ao_trocar_coluna(
    board_client: AsyncClient,
):
    token = await register_user_token(board_client, "moved-owner@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Movimentação no contrato"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]
    origem_id = board["columns"][0]["id"]
    destino_id = board["columns"][1]["id"]

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={"column_id": origem_id, "title": "Cartão enxuto"},
    )
    assert created.status_code == 201
    task = created.json()
    task_id = task["id"]
    assert datetime.fromisoformat(task["moved_at"]).tzinfo is not None
    assert datetime.fromisoformat(task["moved_at"]).utcoffset() == UTC.utcoffset(None)

    antigo = datetime(2020, 1, 1, 12, 0, tzinfo=UTC)
    async with board_client.board_session_factory() as session:
        entity = await session.get(Task, uuid.UUID(task_id))
        entity.moved_at = antigo
        await session.commit()

    board_detail = await board_client.get(f"/api/v1/boards/{board_id}", headers=headers)
    assert board_detail.status_code == 200
    no_quadro = next(
        item
        for column in board_detail.json()["columns"]
        for item in column["tasks"]
        if item["id"] == task_id
    )
    movida_no_quadro = datetime.fromisoformat(no_quadro["moved_at"])
    assert movida_no_quadro == antigo
    assert movida_no_quadro.tzinfo is not None

    detail = await board_client.get(f"/api/v1/boards/tasks/{task_id}", headers=headers)
    assert detail.status_code == 200
    movida_no_detalhe = datetime.fromisoformat(detail.json()["moved_at"])
    assert movida_no_detalhe == antigo
    assert movida_no_detalhe.tzinfo is not None

    edited = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={
            "title": "Só o título",
            "description": "Descrição nova",
            "assignee_id": board["owner_id"],
            "priority": "high",
            "due_date": "2026-12-20T12:00:00Z",
        },
    )
    assert edited.status_code == 200, edited.text
    assert datetime.fromisoformat(edited.json()["moved_at"]) == antigo

    moved = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"column_id": destino_id},
    )
    assert moved.status_code == 200, moved.text
    movida = datetime.fromisoformat(moved.json()["moved_at"])
    assert movida > antigo
    assert movida.tzinfo is not None
    assert movida.utcoffset() == UTC.utcoffset(None)


async def _preparar_quadro_com_membros(
    client: AsyncClient, titulo: str, *emails: str
) -> tuple[dict, dict[str, User]]:
    owner_token = await register_user_token(client, f"{titulo}@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    board_response = await client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": titulo}
    )
    assert board_response.status_code == 201, board_response.text
    board = board_response.json()
    usuarios: dict[str, User] = {}
    for email in emails:
        usuarios[email] = await add_board_member(
            client, board["id"], owner_headers, email, "member"
        )
    return board, usuarios


@pytest.mark.asyncio
@pytest.mark.parametrize("source_status", ["backlog", "refinement", "todo"])
async def test_mover_da_pre_trabalho_para_em_andamento_atribui_quem_moveu_na_rota(
    board_client: AsyncClient, source_status: str
):
    board, usuarios = await _preparar_quadro_com_membros(
        board_client, f"rota-{source_status}", f"membro-{source_status}@example.com"
    )
    email_membro = f"membro-{source_status}@example.com"
    membro = usuarios[email_membro]
    membro_token = await login_token(board_client, email_membro)
    membro_headers = {"Authorization": f"Bearer {membro_token}"}
    origem = coluna_por_status(board["columns"], source_status)
    destino = coluna_por_status(board["columns"], "in_progress")

    owner_token = await login_token(board_client, f"rota-{source_status}@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": origem["id"], "title": "Puxar pela rota"},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    moved = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=membro_headers,
        json={"column_id": destino["id"]},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["assignee_id"] == str(membro.id)

    activity = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}/activity", headers=membro_headers
    )
    assert activity.status_code == 200, activity.text
    item = activity.json()["items"][0]
    assert "Movida para coluna Em andamento" in item["description"]
    assert "Responsável definido automaticamente" in item["description"]
    assert item["actor"]["id"] == str(membro.id)

    notifications = await board_client.get("/api/v1/notificacoes", headers=membro_headers)
    assert notifications.status_code == 200
    assert notifications.json()["items"] == []


@pytest.mark.asyncio
async def test_mover_com_responsavel_existente_mantem_no_quadro(board_client: AsyncClient):
    board, usuarios = await _preparar_quadro_com_membros(
        board_client,
        "rota-existente",
        "responsavel-existente@example.com",
        "movedor-existente@example.com",
    )
    owner_token = await login_token(board_client, "rota-existente@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    movedor_token = await login_token(board_client, "movedor-existente@example.com")
    movedor_headers = {"Authorization": f"Bearer {movedor_token}"}
    origem = coluna_por_status(board["columns"], "todo")
    destino = coluna_por_status(board["columns"], "in_progress")
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": origem["id"],
            "title": "Responsável existente",
            "assignee_id": str(usuarios["responsavel-existente@example.com"].id),
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    moved = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=movedor_headers,
        json={"column_id": destino["id"]},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["assignee_id"] == str(usuarios["responsavel-existente@example.com"].id)

    activity = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}/activity", headers=owner_headers
    )
    assert "Responsável definido automaticamente" not in activity.json()["items"][0]["description"]


@pytest.mark.asyncio
async def test_responsavel_explicito_no_patch_precede_o_auto_assign_na_rota(
    board_client: AsyncClient,
):
    board, usuarios = await _preparar_quadro_com_membros(
        board_client,
        "rota-explicito",
        "responsavel-explicito@example.com",
        "movedor-explicito@example.com",
    )
    owner_token = await login_token(board_client, "rota-explicito@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    movedor_token = await login_token(board_client, "movedor-explicito@example.com")
    movedor_headers = {"Authorization": f"Bearer {movedor_token}"}
    origem = coluna_por_status(board["columns"], "backlog")
    destino = coluna_por_status(board["columns"], "in_progress")
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": origem["id"], "title": "Atribuição explícita"},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    responsavel_id = str(usuarios["responsavel-explicito@example.com"].id)

    moved = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=movedor_headers,
        json={"column_id": destino["id"], "assignee_id": responsavel_id},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["assignee_id"] == responsavel_id

    activity = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}/activity", headers=owner_headers
    )
    assert "Responsável definido automaticamente" not in activity.json()["items"][0]["description"]

    responsavel_token = await login_token(board_client, "responsavel-explicito@example.com")
    notificacoes = await board_client.get(
        "/api/v1/notificacoes",
        headers={"Authorization": f"Bearer {responsavel_token}"},
    )
    assert notificacoes.status_code == 200
    itens = notificacoes.json()["items"]
    assert [item["type"] for item in itens] == ["task_assigned"]
    assert itens[0]["actor"]["email"] == "movedor-explicito@example.com"

    movedor_notificacoes = await board_client.get("/api/v1/notificacoes", headers=movedor_headers)
    assert movedor_notificacoes.json()["items"] == []


@pytest.mark.asyncio
async def test_viewer_nao_pode_mover_para_em_andamento(board_client: AsyncClient):
    owner_token = await register_user_token(board_client, "viewer-owner@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    board_response = await board_client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": "Viewer bloqueado"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    viewer = await add_board_member(
        board_client, board["id"], owner_headers, "viewer-bloqueado@example.com", "viewer"
    )
    viewer_token = await login_token(board_client, "viewer-bloqueado@example.com")
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    origem = coluna_por_status(board["columns"], "todo")
    destino = coluna_por_status(board["columns"], "in_progress")
    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": origem["id"], "title": "Protegida"},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    response = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=viewer_headers,
        json={"column_id": destino["id"]},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == ("Você não possui permissão suficiente para esta operação")

    detail = await board_client.get(f"/api/v1/boards/tasks/{task_id}", headers=viewer_headers)
    assert detail.status_code == 200
    assert detail.json()["column_id"] == origem["id"]
    assert detail.json()["assignee_id"] is None
    assert detail.json()["assignee_id"] != str(viewer.id)


async def _semear_catalogo_de_tarefa(client: AsyncClient) -> dict[str, object]:
    async with client.board_session_factory() as session:
        backend_area = InterestArea(code="backend", name="Backend")
        frontend_area = InterestArea(code="frontend", name="Frontend")
        python = Technology(name="Python", normalized_name="python", status=CatalogStatus.APPROVED)
        spring = Technology(name="Spring", normalized_name="spring", status=CatalogStatus.APPROVED)
        pending = Technology(
            name="Spring Cloud", normalized_name="spring cloud", status=CatalogStatus.PENDING
        )
        session.add_all([backend_area, frontend_area, python, spring, pending])
        await session.commit()
        return {
            "backend_area": backend_area,
            "frontend_area": frontend_area,
            "python": python,
            "spring": spring,
            "pending": pending,
        }


def _task_tecnologias(task_payload: dict) -> list[str]:
    return sorted(item["name"] for item in task_payload["technologies"])


@pytest.mark.asyncio
async def test_tarefa_area_tecnologias_crud_leituras_e_escrita_parcial(
    board_client: AsyncClient,
):
    owner_token = await register_user_token(board_client, "classificacao@example.com")
    headers = {"Authorization": f"Bearer {owner_token}"}
    catalogo = await _semear_catalogo_de_tarefa(board_client)
    backend_area = catalogo["backend_area"]
    frontend_area = catalogo["frontend_area"]
    python = catalogo["python"]
    spring = catalogo["spring"]

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Classificação de tarefas"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    board_id = board["id"]
    column_id = coluna_por_status(board["columns"], "todo")["id"]

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": column_id,
            "title": "Integração de pagamento",
            "area_id": str(backend_area.id),
            "technology_ids": [str(python.id), str(spring.id), str(python.id)],
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    task_id = task["id"]
    assert task["area"] == {"id": str(backend_area.id), "name": "Backend"}
    assert _task_tecnologias(task) == ["Python", "Spring"]

    board_read = await board_client.get(f"/api/v1/boards/{board_id}", headers=headers)
    assert board_read.status_code == 200
    tarefa_no_quadro = next(
        tarefa
        for column in board_read.json()["columns"]
        for tarefa in column["tasks"]
        if tarefa["id"] == task_id
    )
    assert tarefa_no_quadro["area"] == {"id": str(backend_area.id), "name": "Backend"}
    assert _task_tecnologias(tarefa_no_quadro) == ["Python", "Spring"]

    detail = await board_client.get(f"/api/v1/boards/tasks/{task_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["area"] == {"id": str(backend_area.id), "name": "Backend"}
    assert _task_tecnologias(detail.json()) == ["Python", "Spring"]

    only_title = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"title": "Integração de pagamento revisada"},
    )
    assert only_title.status_code == 200, only_title.text
    assert only_title.json()["area"] == {"id": str(backend_area.id), "name": "Backend"}
    assert _task_tecnologias(only_title.json()) == ["Python", "Spring"]

    cleared = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"area_id": None, "technology_ids": []},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["area"] is None
    assert cleared.json()["technologies"] == []

    activity = await board_client.get(f"/api/v1/boards/tasks/{task_id}/activity", headers=headers)
    assert activity.status_code == 200
    descricao = activity.json()["items"][0]["description"]
    assert "Alterado área de 'Backend' para vazio" in descricao
    assert "Alterado tecnologias de 'Python, Spring' para vazio" in descricao

    updated = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=headers,
        json={"area_id": str(frontend_area.id), "technology_ids": [str(spring.id)]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["area"] == {"id": str(frontend_area.id), "name": "Frontend"}
    assert _task_tecnologias(updated.json()) == ["Spring"]


@pytest.mark.asyncio
async def test_tarefa_area_tecnologias_validacoes_e_papel_viewer(
    board_client: AsyncClient,
):
    owner_token = await register_user_token(board_client, "validador-owner@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    catalogo = await _semear_catalogo_de_tarefa(board_client)
    backend_area = catalogo["backend_area"]
    python = catalogo["python"]
    pending = catalogo["pending"]
    board_response = await board_client.post(
        "/api/v1/boards", headers=owner_headers, json={"title": "Permissões de classificação"}
    )
    board = board_response.json()
    board_id = board["id"]
    column_id = coluna_por_status(board["columns"], "todo")["id"]
    await add_board_member(
        board_client, board_id, owner_headers, "classificacao-viewer@example.com", "viewer"
    )
    await add_board_member(
        board_client, board_id, owner_headers, "classificacao-member@example.com", "member"
    )
    viewer_token = await login_token(board_client, "classificacao-viewer@example.com")
    member_token = await login_token(board_client, "classificacao-member@example.com")
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    member_headers = {"Authorization": f"Bearer {member_token}"}

    invalid_area = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": column_id,
            "title": "Área inexistente",
            "area_id": str(uuid.uuid4()),
        },
    )
    assert invalid_area.status_code == 422
    assert "área selecionada não existe" in invalid_area.json()["error"]

    invalid_technology = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": column_id,
            "title": "Tecnologia inexistente",
            "technology_ids": [str(uuid.uuid4())],
        },
    )
    assert invalid_technology.status_code == 422
    assert "tecnologias não existem" in invalid_technology.json()["error"]

    pending_technology = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": column_id,
            "title": "Tecnologia pendente",
            "technology_ids": [str(pending.id)],
        },
    )
    assert pending_technology.status_code == 422
    assert "não estão aprovadas" in pending_technology.json()["error"]

    too_many = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": column_id,
            "title": "Tecnologias demais",
            "technology_ids": [str(uuid.uuid4()) for _ in range(11)],
        },
    )
    assert too_many.status_code == 422
    assert "10 tecnologias" in too_many.text

    created = await board_client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={
            "column_id": column_id,
            "title": "Classificada",
            "area_id": str(backend_area.id),
            "technology_ids": [str(python.id)],
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    viewer_board = await board_client.get(f"/api/v1/boards/{board_id}", headers=viewer_headers)
    assert viewer_board.status_code == 200
    viewer_detail = await board_client.get(
        f"/api/v1/boards/tasks/{task_id}", headers=viewer_headers
    )
    assert viewer_detail.status_code == 200
    assert viewer_detail.json()["area"]["name"] == "Backend"
    assert _task_tecnologias(viewer_detail.json()) == ["Python"]
    viewer_patch = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=viewer_headers,
        json={"area_id": None, "technology_ids": []},
    )
    assert viewer_patch.status_code == 403
    viewer_create = await board_client.post(
        "/api/v1/boards/tasks",
        headers=viewer_headers,
        json={
            "column_id": column_id,
            "title": "Viewer edita",
            "area_id": str(backend_area.id),
        },
    )
    assert viewer_create.status_code == 403

    member_patch = await board_client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=member_headers,
        json={"area_id": None, "technology_ids": []},
    )
    assert member_patch.status_code == 200, member_patch.text
    assert member_patch.json()["area"] is None
    assert member_patch.json()["technologies"] == []


@pytest.mark.asyncio
async def test_busca_de_tecnologias_autenticada_retorna_apenas_aprovadas(
    board_client: AsyncClient,
):
    async with board_client.board_session_factory() as session:
        session.add_all(
            [
                Technology(
                    name="Spring Boot",
                    normalized_name="spring boot",
                    status=CatalogStatus.APPROVED,
                ),
                Technology(
                    name="Café",
                    normalized_name="cafe",
                    status=CatalogStatus.APPROVED,
                ),
                Technology(
                    name="Spring Cloud",
                    normalized_name="spring cloud",
                    status=CatalogStatus.PENDING,
                ),
                Technology(
                    name="Spring Legado",
                    normalized_name="spring legado",
                    status=CatalogStatus.MERGED,
                ),
            ]
        )
        await session.commit()

    unauthenticated = await board_client.get("/api/v1/boards/catalog/technologies?q=spring")
    assert unauthenticated.status_code == 401

    token = await register_user_token(board_client, "busca-tecnologias@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spring = await board_client.get("/api/v1/boards/catalog/technologies?q=SPRING", headers=headers)
    assert spring.status_code == 200, spring.text
    assert [item["name"] for item in spring.json()] == ["Spring Boot"]

    cafe = await board_client.get("/api/v1/boards/catalog/technologies?q=cafe", headers=headers)
    assert cafe.status_code == 200
    assert [item["name"] for item in cafe.json()] == ["Café"]

    empty = await board_client.get("/api/v1/boards/catalog/technologies?q=", headers=headers)
    assert empty.status_code == 200
    assert empty.json() == []


@pytest.mark.asyncio
async def test_admin_de_tecnologias_lista_aprova_mescla_e_busca_continua(
    board_client: AsyncClient,
):
    token = await get_superuser_token(board_client)
    headers = {"Authorization": f"Bearer {token}"}
    agora = datetime.now(UTC)
    async with board_client.board_session_factory() as session:
        admin = await session.scalar(select(User).where(User.email == "admin@example.com"))
        pendente = Technology(
            name="Spring Cloud",
            normalized_name="spring cloud",
            status=CatalogStatus.PENDING,
            created_at=agora - timedelta(minutes=3),
        )
        pendente_nova = Technology(
            name="React Native",
            normalized_name="react native",
            status=CatalogStatus.PENDING,
            created_at=agora - timedelta(minutes=2),
        )
        origem = Technology(
            name="Java",
            normalized_name="java",
            status=CatalogStatus.APPROVED,
            created_at=agora - timedelta(minutes=1),
        )
        destino = Technology(
            name="JavaScript",
            normalized_name="javascript",
            status=CatalogStatus.APPROVED,
            created_at=agora,
        )
        session.add_all([pendente, pendente_nova, origem, destino])
        await session.commit()
        admin_id = str(admin.id)

    pendentes = await board_client.get("/api/v1/boards/catalog/technologies/admin", headers=headers)
    assert pendentes.status_code == 200, pendentes.text
    assert {item["name"] for item in pendentes.json()} == {"Spring Cloud", "React Native"}
    assert set(pendentes.json()[0]) == {
        "id",
        "name",
        "status",
        "merged_into_id",
        "reviewed_by_id",
        "reviewed_at",
        "created_at",
        "updated_at",
    }

    aprovadas = await board_client.get(
        "/api/v1/boards/catalog/technologies/admin?status=approved", headers=headers
    )
    assert aprovadas.status_code == 200
    assert {item["name"] for item in aprovadas.json()} == {"Java", "JavaScript"}

    paginadas = await board_client.get(
        "/api/v1/boards/catalog/technologies/admin?limit=1&offset=1", headers=headers
    )
    assert paginadas.status_code == 200
    assert [item["name"] for item in paginadas.json()] == ["React Native"]

    aprovada = await board_client.patch(
        f"/api/v1/boards/catalog/technologies/{pendente.id}/approve", headers=headers
    )
    assert aprovada.status_code == 200, aprovada.text
    assert aprovada.json()["status"] == "approved"
    assert aprovada.json()["reviewed_by_id"] == admin_id
    assert aprovada.json()["reviewed_at"] is not None

    board_response = await board_client.post(
        "/api/v1/boards", headers=headers, json={"title": "Catálogo admin"}
    )
    assert board_response.status_code == 201
    board = board_response.json()
    column_id = coluna_por_status(board["columns"], "todo")["id"]
    tarefa_so_origem = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": column_id,
            "title": "Só origem",
            "technology_ids": [str(origem.id)],
        },
    )
    tarefa_ambas = await board_client.post(
        "/api/v1/boards/tasks",
        headers=headers,
        json={
            "column_id": column_id,
            "title": "Origem e destino",
            "technology_ids": [str(origem.id), str(destino.id)],
        },
    )
    assert tarefa_so_origem.status_code == 201
    assert tarefa_ambas.status_code == 201

    mesclada = await board_client.post(
        f"/api/v1/boards/catalog/technologies/{origem.id}/merge",
        headers=headers,
        json={"target_id": str(destino.id)},
    )
    assert mesclada.status_code == 200, mesclada.text
    assert mesclada.json()["status"] == "merged"
    assert mesclada.json()["merged_into_id"] == str(destino.id)
    assert mesclada.json()["reviewed_by_id"] == admin_id
    assert mesclada.json()["reviewed_at"] is not None

    for tarefa_id in (tarefa_so_origem.json()["id"], tarefa_ambas.json()["id"]):
        detalhe = await board_client.get(f"/api/v1/boards/tasks/{tarefa_id}", headers=headers)
        assert detalhe.status_code == 200
        assert _task_tecnologias(detalhe.json()) == ["JavaScript"]

    async with board_client.board_session_factory() as session:
        vinculos = list(await session.scalars(select(TaskTechnology)))
    assert all(vinculo.technology_id != origem.id for vinculo in vinculos)
    assert len(vinculos) == 2

    mescladas = await board_client.get(
        "/api/v1/boards/catalog/technologies/admin?status=merged", headers=headers
    )
    assert mescladas.status_code == 200
    assert [item["id"] for item in mescladas.json()] == [str(origem.id)]

    aprovadas_depois = await board_client.get(
        "/api/v1/boards/catalog/technologies/admin?status=approved", headers=headers
    )
    assert {item["id"] for item in aprovadas_depois.json()} == {
        str(destino.id),
        str(pendente.id),
    }

    busca = await board_client.get("/api/v1/boards/catalog/technologies?q=java", headers=headers)
    assert busca.status_code == 200
    assert [item["name"] for item in busca.json()] == ["JavaScript"]


@pytest.mark.asyncio
async def test_admin_de_tecnologias_respeita_permissoes_e_recusa_merge_invalido(
    board_client: AsyncClient,
):
    regular_token = await get_regular_user_token(board_client)
    regular_headers = {"Authorization": f"Bearer {regular_token}"}
    admin_token = await get_superuser_token(board_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    async with board_client.board_session_factory() as session:
        pendente = Technology(
            name="Angular", normalized_name="angular", status=CatalogStatus.PENDING
        )
        origem = Technology(name="Vue", normalized_name="vue", status=CatalogStatus.APPROVED)
        destino = Technology(name="VueJS", normalized_name="vuejs", status=CatalogStatus.APPROVED)
        session.add_all([pendente, origem, destino])
        await session.flush()
        ja_mesclada = Technology(
            name="Vue Legado",
            normalized_name="vue legado",
            status=CatalogStatus.MERGED,
            merged_into_id=destino.id,
        )
        session.add(ja_mesclada)
        await session.commit()

    admin_endpoint = "/api/v1/boards/catalog/technologies/admin"
    approve_endpoint = f"/api/v1/boards/catalog/technologies/{pendente.id}/approve"
    merge_endpoint = f"/api/v1/boards/catalog/technologies/{origem.id}/merge"
    merge_payload = {"target_id": str(destino.id)}

    assert (await board_client.get(admin_endpoint)).status_code == 401
    assert (await board_client.patch(approve_endpoint)).status_code == 401
    assert (await board_client.post(merge_endpoint, json=merge_payload)).status_code == 401

    assert (await board_client.get(admin_endpoint, headers=regular_headers)).status_code == 403
    assert (await board_client.patch(approve_endpoint, headers=regular_headers)).status_code == 403
    assert (
        await board_client.post(merge_endpoint, headers=regular_headers, json=merge_payload)
    ).status_code == 403

    sem_permissao = await board_client.patch(
        f"/api/v1/boards/catalog/technologies/{uuid.uuid4()}/approve",
        headers=admin_headers,
    )
    assert sem_permissao.status_code == 404
    reaprovada = await board_client.patch(
        f"/api/v1/boards/catalog/technologies/{destino.id}/approve", headers=admin_headers
    )
    assert reaprovada.status_code == 409
    auto_mesclagem = await board_client.post(
        f"/api/v1/boards/catalog/technologies/{origem.id}/merge",
        headers=admin_headers,
        json={"target_id": str(origem.id)},
    )
    assert auto_mesclagem.status_code == 409
    origem_inexistente = await board_client.post(
        f"/api/v1/boards/catalog/technologies/{uuid.uuid4()}/merge",
        headers=admin_headers,
        json={"target_id": str(destino.id)},
    )
    assert origem_inexistente.status_code == 404
    destino_inexistente = await board_client.post(
        merge_endpoint,
        headers=admin_headers,
        json={"target_id": str(uuid.uuid4())},
    )
    assert destino_inexistente.status_code == 404
    mesclada_novamente = await board_client.post(
        f"/api/v1/boards/catalog/technologies/{ja_mesclada.id}/merge",
        headers=admin_headers,
        json={"target_id": str(destino.id)},
    )
    assert mesclada_novamente.status_code == 409
    destino_pendente = await board_client.post(
        merge_endpoint,
        headers=admin_headers,
        json={"target_id": str(pendente.id)},
    )
    assert destino_pendente.status_code == 409

    async with board_client.board_session_factory() as session:
        pendente_no_banco = await session.get(Technology, pendente.id)
        origem_no_banco = await session.get(Technology, origem.id)
    assert pendente_no_banco.status == CatalogStatus.PENDING
    assert origem_no_banco.status == CatalogStatus.APPROVED
