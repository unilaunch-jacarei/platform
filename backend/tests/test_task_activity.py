import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import TaskAuditLog
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def activity_client():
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
        client.activity_session_factory = factory
        yield client
    await engine.dispose()


async def register_user(client: AsyncClient, email: str, nome: str) -> tuple[str, User]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": nome},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    async with client.activity_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
    return login.json()["access_token"], user


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_board_with_task(
    client: AsyncClient, owner_headers: dict[str, str], title: str = "Atividade"
) -> tuple[str, str, str]:
    response = await client.post("/api/v1/boards", headers=owner_headers, json={"title": title})
    assert response.status_code == 201, response.text
    board = response.json()
    column_id = next(column["id"] for column in board["columns"] if column["status"] == "todo")
    task_response = await client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": column_id, "title": "Tarefa da atividade"},
    )
    assert task_response.status_code == 201, task_response.text
    return board["id"], column_id, task_response.json()["id"]


async def add_member(
    client: AsyncClient, board_id: str, owner_headers: dict[str, str], user: User, role: str
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(user.id), "role": role},
    )
    assert response.status_code == 201, response.text


@pytest.mark.asyncio
async def test_atividade_une_auditoria_e_comentarios_em_ordem_decrescente(
    activity_client: AsyncClient,
):
    owner_token, owner = await register_user(activity_client, "atividade-owner@example.com", "Ana")
    owner_headers = headers(owner_token)
    board_id, column_id, task_id = await create_board_with_task(activity_client, owner_headers)
    member_token, member = await register_user(
        activity_client, "atividade-member@example.com", "Bruno"
    )
    await add_member(activity_client, board_id, owner_headers, member, "member")
    task_url = f"/api/v1/boards/tasks/{task_id}"

    comment = await activity_client.post(
        f"{task_url}/comments",
        headers=headers(member_token),
        json={"content": "Combinado: entrego a revisão na sexta."},
    )
    assert comment.status_code == 201, comment.text

    edited = await activity_client.patch(task_url, headers=owner_headers, json={"priority": "high"})
    assert edited.status_code == 200, edited.text

    response = await activity_client.get(f"{task_url}/activity", headers=owner_headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert [item["kind"] for item in body["items"]] == ["change", "comment", "change"]
    assert [item["action"] for item in body["items"]] == ["UPDATED", None, "CREATED"]

    changed, commented, created = body["items"]
    assert changed["description"] == "Alterado prioridade de 'Média' para 'Alta'"
    assert changed["actor"]["nome"] == "Ana"
    assert changed["actor"]["email"] == "atividade-owner@example.com"
    assert changed["created_at"]

    assert commented["description"] == "Combinado: entrego a revisão na sexta."
    assert commented["actor"]["nome"] == "Bruno"
    assert commented["created_at"]

    assert created["description"] == "Tarefa criada na coluna A Fazer"
    assert created["actor"]["id"] == str(owner.id)

    assert body["has_more"] is False
    assert body["next_cursor"] is None


@pytest.mark.asyncio
async def test_atividade_pagina_por_cursor_sem_duplicar(activity_client: AsyncClient):
    owner_token, _owner = await register_user(
        activity_client, "atividade-cursor@example.com", "Dora"
    )
    owner_headers = headers(owner_token)
    _board_id, _column_id, task_id = await create_board_with_task(activity_client, owner_headers)
    task_url = f"/api/v1/boards/tasks/{task_id}"

    for index in range(3):
        created = await activity_client.post(
            f"{task_url}/comments",
            headers=owner_headers,
            json={"content": f"Comentário número {index}."},
        )
        assert created.status_code == 201, created.text
    for priority in ("high", "urgent"):
        edited = await activity_client.patch(
            task_url, headers=owner_headers, json={"priority": priority}
        )
        assert edited.status_code == 200, edited.text

    complete = (
        await activity_client.get(f"{task_url}/activity?limit=100", headers=owner_headers)
    ).json()
    expected_ids = [item["id"] for item in complete["items"]]
    assert len(expected_ids) == 6
    assert complete["has_more"] is False

    seen: list[str] = []
    cursor = None
    pages = 0
    while True:
        suffix = f"&cursor={cursor}" if cursor else ""
        page = await activity_client.get(
            f"{task_url}/activity?limit=2{suffix}", headers=owner_headers
        )
        assert page.status_code == 200, page.text
        body = page.json()
        pages += 1
        assert len(body["items"]) <= 2
        seen.extend(item["id"] for item in body["items"])
        if not body["has_more"]:
            assert body["next_cursor"] is None
            break
        assert body["next_cursor"]
        cursor = body["next_cursor"]

    assert seen == expected_ids
    assert len(seen) == len(set(seen))
    assert pages == 3


@pytest.mark.asyncio
async def test_atividade_respeita_o_acesso_ao_quadro(activity_client: AsyncClient):
    owner_token, _owner = await register_user(
        activity_client, "atividade-acesso@example.com", "Eva"
    )
    owner_headers = headers(owner_token)
    board_id, _column_id, task_id = await create_board_with_task(activity_client, owner_headers)
    task_url = f"/api/v1/boards/tasks/{task_id}"

    viewer_token, viewer = await register_user(
        activity_client, "atividade-viewer@example.com", "Fábio"
    )
    await add_member(activity_client, board_id, owner_headers, viewer, "viewer")
    outsider_token, _outsider = await register_user(
        activity_client, "atividade-outsider@example.com", "Gabi"
    )

    viewer_activity = await activity_client.get(
        f"{task_url}/activity", headers=headers(viewer_token)
    )
    assert viewer_activity.status_code == 200
    assert viewer_activity.json()["items"][0]["description"] == ("Tarefa criada na coluna A Fazer")

    outsider_activity = await activity_client.get(
        f"{task_url}/activity", headers=headers(outsider_token)
    )
    assert outsider_activity.status_code == 404

    missing_task = await activity_client.get(
        f"/api/v1/boards/tasks/{uuid.uuid4()}/activity", headers=owner_headers
    )
    assert missing_task.status_code == 404

    broken_cursor = await activity_client.get(
        f"{task_url}/activity?cursor=nao-e-cursor", headers=owner_headers
    )
    assert broken_cursor.status_code == 422

    anonymous = await activity_client.get(f"{task_url}/activity")
    assert anonymous.status_code == 401


@pytest.mark.asyncio
async def test_trecho_do_comentario_na_atividade_e_curto_e_sem_markdown_quebrado(
    activity_client: AsyncClient,
):
    owner_token, _owner = await register_user(
        activity_client, "atividade-trecho@example.com", "Carla"
    )
    owner_headers = headers(owner_token)
    _board_id, _column_id, task_id = await create_board_with_task(activity_client, owner_headers)
    task_url = f"/api/v1/boards/tasks/{task_id}"

    long_line = "palavra " * 40
    comment = await activity_client.post(
        f"{task_url}/comments",
        headers=owner_headers,
        json={"content": f"**Resumo**\n\n{long_line}"},
    )
    assert comment.status_code == 201, comment.text

    body = (await activity_client.get(f"{task_url}/activity", headers=owner_headers)).json()
    description = body["items"][0]["description"]

    assert description.startswith("**Resumo** palavra palavra")
    assert "\n" not in description
    assert description.endswith("…")
    assert len(description) <= 180


@pytest.mark.asyncio
async def test_atividade_omite_trechos_tecnicos_de_auditoria_antiga(activity_client: AsyncClient):
    owner_token, owner = await register_user(activity_client, "atividade-legado@example.com", "Eva")
    owner_headers = headers(owner_token)
    _board_id, _column_id, task_id = await create_board_with_task(
        activity_client, owner_headers, title="Legado"
    )
    task_url = f"/api/v1/boards/tasks/{task_id}"

    async with activity_client.activity_session_factory() as session:
        session.add(
            TaskAuditLog(
                task_id=uuid.UUID(task_id),
                task_title="Tarefa da atividade",
                user_id=owner.id,
                action="UPDATED",
                changes=(
                    "Movida para coluna A Fazer; Alterado column_id de "
                    "'e7a1c3b0-0000-4000-8000-000000000001' para "
                    "'e7a1c3b0-0000-4000-8000-000000000002'"
                ),
            )
        )
        await session.commit()

    response = await activity_client.get(f"{task_url}/activity", headers=owner_headers)
    assert response.status_code == 200, response.text
    changed = next(item for item in response.json()["items"] if item["action"] == "UPDATED")
    assert changed["description"] == "Movida para coluna A Fazer"
