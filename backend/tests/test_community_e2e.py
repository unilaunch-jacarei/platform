"""Fluxo completo da Comunidade com duas contas (S4-13)."""

import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def community_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
    )
    app = create_app()
    engine = create_async_engine(settings.async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register(client: AsyncClient, email: str) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


async def user_id_for(client: AsyncClient, email: str) -> str:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


async def create_board(client: AsyncClient, token: str, title: str = "Projeto E2E") -> dict:
    response = await client.post(
        "/api/v1/boards",
        headers=auth(token),
        json={"title": title, "description": "Projeto da validação E2E"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_member(
    client: AsyncClient, owner: str, board_id: str, user_id: str, role: str = "member"
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=auth(owner),
        json={"user_id": user_id, "role": role},
    )
    assert response.status_code == 201, response.text


async def create_post(
    client: AsyncClient, token: str, content: str, project_id: str | None = None
) -> dict:
    payload: dict[str, str] = {"content": content}
    if project_id is not None:
        payload["project_id"] = project_id
    response = await client.post("/api/v1/posts", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def feed(client: AsyncClient, token: str, **params: str) -> list[dict]:
    response = await client.get("/api/v1/posts", headers=auth(token), params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def create_task(client: AsyncClient, token: str, column_id: str, title: str) -> dict:
    response = await client.post(
        "/api/v1/boards/tasks",
        headers=auth(token),
        json={"column_id": column_id, "title": title},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def move_task(client: AsyncClient, token: str, task_id: str, column_id: str) -> dict:
    response = await client.patch(
        f"/api/v1/boards/tasks/{task_id}",
        headers=auth(token),
        json={"column_id": column_id},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_fluxo_completo_entre_duas_contas(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "leitor@example.com")
    b_id = await user_id_for(client, "leitor@example.com")
    board = await create_board(client, token_a)
    await add_member(client, token_a, board["id"], b_id)

    post = await create_post(client, token_a, "Publicação da A")
    liked = await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token_b))
    saved = await client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token_b))
    comment = await client.post(
        f"/api/v1/posts/{post['id']}/comments",
        headers=auth(token_b),
        json={"content": "Comentário da B"},
    )
    assert liked.status_code == 200, liked.text
    assert saved.status_code == 200, saved.text
    assert comment.status_code == 201, comment.text
    reply = await client.post(
        f"/api/v1/posts/{post['id']}/comments/{comment.json()['id']}/reply",
        headers=auth(token_b),
        json={"content": "Resposta da B"},
    )
    assert reply.status_code == 201, reply.text

    # Cada request abre uma sessão nova: a nova leitura equivale a recarregar.
    refreshed = next(item for item in await feed(client, token_b) if item["id"] == post["id"])
    assert refreshed["content"] == "Publicação da A"
    assert refreshed["likes_count"] == 1
    assert refreshed["comments_count"] == 2
    assert refreshed["liked"] is True
    assert refreshed["saved"] is True

    saved_feed = (await client.get("/api/v1/posts/saved", headers=auth(token_b))).json()["items"]
    assert {item["id"] for item in saved_feed} == {post["id"]}

    comments = (
        await client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(token_b))
    ).json()["items"]
    assert len(comments) == 1
    assert comments[0]["content"] == "Comentário da B"
    assert len(comments[0]["replies"]) == 1
    assert comments[0]["replies"][0]["content"] == "Resposta da B"


async def test_exclusao_por_terceiros(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "leitor@example.com")
    token_c = await register(client, "estranho@example.com")
    post = await create_post(client, token_a, "Publicação da A")
    comment = await client.post(
        f"/api/v1/posts/{post['id']}/comments",
        headers=auth(token_b),
        json={"content": "Comentário da B"},
    )
    reply = await client.post(
        f"/api/v1/posts/{post['id']}/comments/{comment.json()['id']}/reply",
        headers=auth(token_b),
        json={"content": "Resposta da B"},
    )
    await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token_b))
    await client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token_b))
    assert comment.status_code == 201, comment.text
    assert reply.status_code == 201, reply.text

    third_party = await client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token_c))
    other_user = await client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token_b))
    assert third_party.status_code == 403
    assert other_user.status_code == 403

    owner = await client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token_a))
    assert owner.status_code == 204
    assert post["id"] not in {item["id"] for item in await feed(client, token_a)}
    assert (
        await client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(token_a))
    ).status_code == 404


async def test_acesso_restrito_a_publicacao_de_projeto(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "leitor@example.com")
    token_c = await register(client, "estranho@example.com")
    b_id = await user_id_for(client, "leitor@example.com")
    board = await create_board(client, token_a)
    await add_member(client, token_a, board["id"], b_id)
    post = await create_post(client, token_a, "Conteúdo restrito", board["id"])

    assert post["id"] not in {item["id"] for item in await feed(client, token_c)}
    assert post["id"] in {item["id"] for item in await feed(client, token_b)}

    outsider_delete = await client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token_c))
    outsider_like = await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token_c))
    outsider_comments = await client.get(
        f"/api/v1/posts/{post['id']}/comments", headers=auth(token_c)
    )
    outsider_comment = await client.post(
        f"/api/v1/posts/{post['id']}/comments",
        headers=auth(token_c),
        json={"content": "intruso"},
    )
    outsider_post = await client.post(
        "/api/v1/posts",
        headers=auth(token_c),
        json={"content": "publicação", "project_id": board["id"]},
    )
    assert outsider_delete.status_code == 404
    assert outsider_like.status_code == 404
    assert outsider_comments.status_code == 404
    assert outsider_comment.status_code == 404
    assert outsider_post.status_code == 403

    member_like = await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token_b))
    member_comment = await client.post(
        f"/api/v1/posts/{post['id']}/comments",
        headers=auth(token_b),
        json={"content": "comentário do membro"},
    )
    assert member_like.status_code == 200
    assert member_comment.status_code == 201


async def test_eventos_automaticos_nao_duplicam(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "leitor@example.com")
    b_id = await user_id_for(client, "leitor@example.com")
    board = await create_board(client, token_a)
    await add_member(client, token_a, board["id"], b_id)
    backlog = next(column for column in board["columns"] if column["status"] == "backlog")
    done = next(column for column in board["columns"] if column["status"] == "done")

    task = await create_task(client, token_a, backlog["id"], "Tarefa E2E")
    await move_task(client, token_a, task["id"], done["id"])
    await move_task(client, token_a, task["id"], backlog["id"])
    await move_task(client, token_a, task["id"], done["id"])

    tasks = [
        item
        for item in await feed(client, token_a, post_type="task")
        if item["event_id"] == task["id"]
    ]
    assert len(tasks) == 1
    assert "Tarefa E2E" in tasks[0]["content"]

    badge = await client.post(
        "/api/v1/badges",
        headers=auth(token_a),
        json={"name": "Destaque E2E", "board_id": board["id"], "grant_type": "merit"},
    )
    assert badge.status_code == 201, badge.text
    badge_id = badge.json()["id"]
    first = await client.post(
        f"/api/v1/badges/{badge_id}/conceder",
        headers=auth(token_a),
        json={"user_id": b_id, "justification": "Destaque no projeto"},
    )
    assert first.status_code == 201, first.text
    award_id = first.json()["id"]
    second = await client.post(
        f"/api/v1/badges/{badge_id}/conceder",
        headers=auth(token_a),
        json={"user_id": b_id, "justification": "Destaque no projeto"},
    )
    assert second.status_code == 409

    badges_b = [
        item
        for item in await feed(client, token_b, post_type="badge")
        if item["event_id"] == award_id
    ]
    badges_a = [
        item
        for item in await feed(client, token_a, post_type="badge")
        if item["event_id"] == award_id
    ]
    assert len(badges_b) == 1
    assert len(badges_a) == 1


async def test_viewer_le_mas_nao_escreve_em_publicacao_de_projeto(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "viewer@example.com")
    b_id = await user_id_for(client, "viewer@example.com")
    board = await create_board(client, token_a)
    added = await client.post(
        f"/api/v1/boards/{board['id']}/members",
        headers=auth(token_a),
        json={"user_id": b_id, "role": "viewer"},
    )
    assert added.status_code == 201, added.text
    post = await create_post(client, token_a, "Conteúdo do projeto", board["id"])

    read = await client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(token_b))
    like = await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token_b))
    comment = await client.post(
        f"/api/v1/posts/{post['id']}/comments",
        headers=auth(token_b),
        json={"content": "comentário do viewer"},
    )
    save = await client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token_b))
    publish = await client.post(
        "/api/v1/posts",
        headers=auth(token_b),
        json={"content": "publicação", "project_id": board["id"]},
    )
    assert read.status_code == 200
    assert like.status_code == 403
    assert comment.status_code == 403
    assert save.status_code == 200
    assert publish.status_code == 403
    assert publish.json()["error"] == "Seu papel no projeto não permite publicar"


async def test_limite_de_publicacao_por_conta(community_client):
    client = community_client
    token_a = await register(client, "autor@example.com")
    token_b = await register(client, "leitor@example.com")
    for _ in range(5):
        await create_post(client, token_a, "Publicação da A")

    blocked = await client.post(
        "/api/v1/posts", headers=auth(token_a), json={"content": "Excedente da A"}
    )
    other = await create_post(client, token_b, "Publicação da B")

    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limit_exceeded"
    assert other["content"] == "Publicação da B"


async def test_operacoes_exigem_autenticacao(community_client):
    client = community_client
    post_id = uuid.uuid4()
    comment_id = uuid.uuid4()

    requests = [
        ("GET", "/api/v1/posts"),
        ("POST", "/api/v1/posts"),
        ("GET", f"/api/v1/posts/{post_id}/comments"),
        ("POST", f"/api/v1/posts/{post_id}/like"),
        ("POST", f"/api/v1/posts/{post_id}/bookmark"),
        ("POST", f"/api/v1/posts/{post_id}/comments"),
        ("POST", f"/api/v1/comments/{comment_id}/like"),
    ]
    for method, path in requests:
        response = await client.request(method, path, json={"content": "x"})
        assert response.status_code == 401, f"{method} {path}: {response.status_code}"
