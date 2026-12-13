import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import TaskCommentMention
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def mentions_client():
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
        client.mentions_session_factory = factory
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
    async with client.mentions_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
    return login.json()["access_token"], user


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_board_with_task(
    client: AsyncClient, owner_headers: dict[str, str], title: str = "Menções"
) -> tuple[str, str]:
    response = await client.post("/api/v1/boards", headers=owner_headers, json={"title": title})
    assert response.status_code == 201, response.text
    board = response.json()
    task_response = await client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": board["columns"][0]["id"], "title": "Tarefa mencionada"},
    )
    assert task_response.status_code == 201, task_response.text
    return board["id"], task_response.json()["id"]


async def add_member(
    client: AsyncClient, board_id: str, owner_headers: dict[str, str], user: User, role: str
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=owner_headers,
        json={"user_id": str(user.id), "role": role},
    )
    assert response.status_code == 201, response.text


async def create_comment(
    client: AsyncClient, task_id: str, token: str, content: str, parent_id: str | None = None
) -> dict:
    body: dict[str, object] = {"content": content}
    if parent_id is not None:
        body["parent_id"] = parent_id
    response = await client.post(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=headers(token), json=body
    )
    assert response.status_code == 201, response.text
    return response.json()


async def stored_mentions(client: AsyncClient) -> set[tuple[str, str]]:
    async with client.mentions_session_factory() as session:
        rows = await session.execute(
            select(TaskCommentMention.comment_id, TaskCommentMention.user_id)
        )
        return {(str(comment_id), str(user_id)) for comment_id, user_id in rows.all()}


@pytest.mark.asyncio
async def test_mencao_a_membro_do_quadro_registra_vinculo_com_identidade(
    mentions_client: AsyncClient,
):
    owner_token, owner = await register_user(mentions_client, "dono@example.com", "Dono")
    member_token, member = await register_user(mentions_client, "membro@example.com", "Ana Paula")
    _, viewer = await register_user(mentions_client, "leitor@example.com", "Leitor")
    owner_headers = headers(owner_token)
    board_id, task_id = await create_board_with_task(mentions_client, owner_headers)
    await add_member(mentions_client, board_id, owner_headers, member, "member")
    await add_member(mentions_client, board_id, owner_headers, viewer, "viewer")

    comment = await create_comment(
        mentions_client,
        task_id,
        owner_token,
        "Oi @Ana Paula, o @Leitor pode acompanhar.",
    )

    assert comment["mentions"] == [
        {"id": str(member.id), "email": "membro@example.com", "nome": "Ana Paula", "imagem": None},
        {"id": str(viewer.id), "email": "leitor@example.com", "nome": "Leitor", "imagem": None},
    ]
    assert await stored_mentions(mentions_client) == {
        (comment["id"], str(member.id)),
        (comment["id"], str(viewer.id)),
    }

    listed = await mentions_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=headers(member_token)
    )
    assert listed.status_code == 200, listed.text
    assert [item["mentions"][0]["nome"] for item in listed.json()] == ["Ana Paula"]


@pytest.mark.asyncio
async def test_mencao_a_quem_nao_e_do_quadro_nao_gera_vinculo(mentions_client: AsyncClient):
    owner_token, _ = await register_user(mentions_client, "dono2@example.com", "Dono")
    await register_user(mentions_client, "forasteiro@example.com", "Forasteiro")
    owner_headers = headers(owner_token)
    _, task_id = await create_board_with_task(mentions_client, owner_headers)

    comment = await create_comment(
        mentions_client, task_id, owner_token, "@Forasteiro e @Ninguém, olhem isso."
    )

    assert comment["mentions"] == []
    assert await stored_mentions(mentions_client) == set()


@pytest.mark.asyncio
async def test_edicao_recalcula_as_mencoes_do_comentario(mentions_client: AsyncClient):
    owner_token, _ = await register_user(mentions_client, "dono3@example.com", "Dono")
    _, member = await register_user(mentions_client, "membro3@example.com", "Bruno")
    owner_headers = headers(owner_token)
    board_id, task_id = await create_board_with_task(mentions_client, owner_headers)
    await add_member(mentions_client, board_id, owner_headers, member, "member")
    comment = await create_comment(mentions_client, task_id, owner_token, "Oi @Bruno")

    edited = await mentions_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=owner_headers,
        json={"content": "Mudou de ideia, sem menção."},
    )

    assert edited.status_code == 200, edited.text
    assert edited.json()["mentions"] == []
    assert await stored_mentions(mentions_client) == set()


@pytest.mark.asyncio
async def test_resposta_mostra_o_comentario_de_topo_e_o_autor_respondido(
    mentions_client: AsyncClient,
):
    owner_token, owner = await register_user(mentions_client, "dono4@example.com", "Dono")
    member_token, member = await register_user(mentions_client, "membro4@example.com", "Membro")
    owner_headers = headers(owner_token)
    board_id, task_id = await create_board_with_task(mentions_client, owner_headers)
    await add_member(mentions_client, board_id, owner_headers, member, "member")

    top = await create_comment(mentions_client, task_id, member_token, "Comentário de topo")
    reply = await create_comment(
        mentions_client, task_id, owner_token, "Concordo, @Membro.", top["id"]
    )

    assert reply["parent_id"] == top["id"]
    assert reply["parent"] == {
        "id": top["id"],
        "author": {
            "id": str(member.id),
            "email": "membro4@example.com",
            "nome": "Membro",
            "imagem": None,
        },
    }
    assert top["parent"] is None
    assert [item["id"] for item in reply["mentions"]] == [str(member.id)]


@pytest.mark.asyncio
async def test_permissao_de_menção_segue_o_papel_no_quadro(mentions_client: AsyncClient):
    owner_token, _ = await register_user(mentions_client, "dono5@example.com", "Dono")
    viewer_token, _ = await register_user(mentions_client, "leitor5@example.com", "Leitor")
    outsider_token, _ = await register_user(mentions_client, "fora5@example.com", "Fora")
    owner_headers = headers(owner_token)
    board_id, task_id = await create_board_with_task(mentions_client, owner_headers)
    async with mentions_client.mentions_session_factory() as session:
        viewer = await session.scalar(select(User).where(User.email == "leitor5@example.com"))
    await add_member(mentions_client, board_id, owner_headers, viewer, "viewer")

    viewer_write = await mentions_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=headers(viewer_token),
        json={"content": "Deixa eu mencionar @Dono"},
    )
    assert viewer_write.status_code == 403

    outsider_write = await mentions_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=headers(outsider_token),
        json={"content": "De fora, @Dono"},
    )
    assert outsider_write.status_code == 403

    missing_task = await mentions_client.post(
        f"/api/v1/boards/tasks/{uuid.uuid4()}/comments",
        headers=owner_headers,
        json={"content": "Tarefa que não existe"},
    )
    assert missing_task.status_code == 404
