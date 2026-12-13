import uuid

import pytest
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
async def comments_client():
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
        client.comments_session_factory = factory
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
    async with client.comments_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
    return login.json()["access_token"], user


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_board_with_task(
    client: AsyncClient, owner_headers: dict[str, str], title: str = "Conversa"
) -> tuple[str, str, str]:
    response = await client.post("/api/v1/boards", headers=owner_headers, json={"title": title})
    assert response.status_code == 201, response.text
    board = response.json()
    column_id = board["columns"][0]["id"]
    task_response = await client.post(
        "/api/v1/boards/tasks",
        headers=owner_headers,
        json={"column_id": column_id, "title": "Tarefa da conversa"},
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


@pytest.mark.asyncio
async def test_member_cria_comentario_e_viewer_le_em_ordem_cronologica(
    comments_client: AsyncClient,
):
    owner_token, owner = await register_user(comments_client, "dono@example.com", "Dono")
    member_token, member = await register_user(comments_client, "membro@example.com", "Membro")
    viewer_token, viewer = await register_user(comments_client, "leitor@example.com", "Leitor")
    owner_headers = headers(owner_token)
    board_id, _, task_id = await create_board_with_task(comments_client, owner_headers)
    await add_member(comments_client, board_id, owner_headers, member, "member")
    await add_member(comments_client, board_id, owner_headers, viewer, "viewer")

    first = await create_comment(
        comments_client, task_id, member_token, "Primeira mensagem\ncom quebra"
    )
    second = await create_comment(comments_client, task_id, member_token, "**Segunda** mensagem")

    assert first["task_id"] == task_id
    assert first["parent_id"] is None
    assert first["content"] == "Primeira mensagem\ncom quebra"
    assert "<br" in first["content_html"]
    assert first["author"] == {
        "id": str(member.id),
        "email": "membro@example.com",
        "nome": "Membro",
        "imagem": None,
    }
    assert first["is_own"] is True
    assert first["is_edited"] is False
    assert first["edited_at"] is None
    assert "<strong>Segunda</strong>" in second["content_html"]

    listed = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=headers(viewer_token)
    )
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert [item["id"] for item in items] == [first["id"], second["id"]]
    assert all(item["is_own"] is False for item in items)
    assert items[0]["author"]["nome"] == "Membro"

    owner_view = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=owner_headers
    )
    assert owner_view.status_code == 200
    assert all(item["is_own"] is False for item in owner_view.json())


@pytest.mark.asyncio
async def test_viewer_nao_escreve_e_forasteiro_nao_le(comments_client: AsyncClient):
    owner_token, owner = await register_user(comments_client, "dono2@example.com", "Dono")
    viewer_token, viewer = await register_user(comments_client, "leitor2@example.com", "Leitor")
    outsider_token, _ = await register_user(comments_client, "fora@example.com", "Fora")
    owner_headers = headers(owner_token)
    board_id, _, task_id = await create_board_with_task(comments_client, owner_headers)
    await add_member(comments_client, board_id, owner_headers, viewer, "viewer")
    comment = await create_comment(comments_client, task_id, owner_token, "Oi")

    create_response = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=headers(viewer_token),
        json={"content": "Quero escrever"},
    )
    assert create_response.status_code == 403

    edit_response = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(viewer_token),
        json={"content": "Edição do leitor"},
    )
    assert edit_response.status_code == 403

    delete_response = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}", headers=headers(viewer_token)
    )
    assert delete_response.status_code == 403

    outsider_list = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=headers(outsider_token)
    )
    assert outsider_list.status_code == 404

    outsider_create = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=headers(outsider_token),
        json={"content": "De fora"},
    )
    assert outsider_create.status_code == 404

    outsider_edit = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(outsider_token),
        json={"content": "Edição de fora"},
    )
    assert outsider_edit.status_code == 404

    outsider_delete = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(outsider_token),
    )
    assert outsider_delete.status_code == 404

    missing_task = await comments_client.get(
        f"/api/v1/boards/tasks/{uuid.uuid4()}/comments", headers=headers(owner_token)
    )
    assert missing_task.status_code == 404


@pytest.mark.asyncio
async def test_autor_edita_o_proprio_comentario_e_registra_edited_at(comments_client: AsyncClient):
    owner_token, owner = await register_user(comments_client, "dono3@example.com", "Dono")
    member_token, member = await register_user(comments_client, "membro3@example.com", "Membro")
    other_token, other = await register_user(comments_client, "outro3@example.com", "Outro")
    owner_headers = headers(owner_token)
    board_id, _, task_id = await create_board_with_task(comments_client, owner_headers)
    await add_member(comments_client, board_id, owner_headers, member, "member")
    await add_member(comments_client, board_id, owner_headers, other, "admin")
    comment = await create_comment(comments_client, task_id, member_token, "Antes")

    edited = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(member_token),
        json={"content": "Depois com *ênfase*"},
    )
    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["content"] == "Depois com *ênfase*"
    assert "<em>ênfase</em>" in body["content_html"]
    assert body["edited_at"] is not None
    assert body["is_edited"] is True
    assert body["created_at"] == comment["created_at"]

    admin_edit = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(other_token),
        json={"content": "Edição do admin"},
    )
    assert admin_edit.status_code == 403

    owner_edit = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=owner_headers,
        json={"content": "Edição do dono"},
    )
    assert owner_edit.status_code == 403

    empty_edit = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{comment['id']}",
        headers=headers(member_token),
        json={"content": "   "},
    )
    assert empty_edit.status_code == 422


@pytest.mark.asyncio
async def test_autor_apaga_o_proprio_e_admin_apaga_qualquer_comentario(
    comments_client: AsyncClient,
):
    owner_token, owner = await register_user(comments_client, "dono4@example.com", "Dono")
    member_token, member = await register_user(comments_client, "membro4@example.com", "Membro")
    admin_token, admin = await register_user(comments_client, "admin4@example.com", "Admin")
    owner_headers = headers(owner_token)
    board_id, _, task_id = await create_board_with_task(comments_client, owner_headers)
    await add_member(comments_client, board_id, owner_headers, member, "member")
    await add_member(comments_client, board_id, owner_headers, admin, "admin")

    from_member = await create_comment(comments_client, task_id, member_token, "Meu")
    from_owner = await create_comment(comments_client, task_id, owner_token, "Do dono")

    forbidden = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{from_owner['id']}",
        headers=headers(member_token),
    )
    assert forbidden.status_code == 403

    own_delete = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{from_member['id']}",
        headers=headers(member_token),
    )
    assert own_delete.status_code == 204

    admin_delete = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{from_owner['id']}",
        headers=headers(admin_token),
    )
    assert admin_delete.status_code == 204

    listed = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=owner_headers
    )
    assert listed.json() == []

    missing = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{from_owner['id']}",
        headers=owner_headers,
    )
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_markdown_e_sanitizado_e_o_limite_de_caracteres_e_recusado(
    comments_client: AsyncClient,
):
    owner_token, _ = await register_user(comments_client, "dono5@example.com", "Dono")
    owner_headers = headers(owner_token)
    _, _, task_id = await create_board_with_task(comments_client, owner_headers)

    comment = await create_comment(
        comments_client,
        task_id,
        owner_token,
        "**forte**\n\n- um\n- dois\n\n<script>alert('x')</script>\n\n[link](javascript:alert(1))",
    )
    html = comment["content_html"]
    assert "<strong>forte</strong>" in html
    assert html.count("<li>") == 2
    assert "<script" not in html
    assert "<a" not in html
    assert "&lt;script&gt;" in html

    too_long = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=owner_headers,
        json={"content": "a" * 5001},
    )
    assert too_long.status_code == 422
    assert "5.000" in too_long.text

    at_limit = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=owner_headers,
        json={"content": "a" * 5000},
    )
    assert at_limit.status_code == 201

    unknown_field = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=owner_headers,
        json={"content": "Oi", "autor": "outra pessoa"},
    )
    assert unknown_field.status_code == 422


@pytest.mark.asyncio
async def test_resposta_de_tarefa_vincula_ao_comentario_de_topo_do_mesmo_quadro(
    comments_client: AsyncClient,
):
    owner_token, _ = await register_user(comments_client, "dono6@example.com", "Dono")
    owner_headers = headers(owner_token)
    board_id, _, task_id = await create_board_with_task(comments_client, owner_headers)
    other_board_id, _, other_task_id = await create_board_with_task(
        comments_client, owner_headers, "Outro quadro"
    )
    assert board_id != other_board_id

    top = await create_comment(comments_client, task_id, owner_token, "Comentário de topo")
    reply = await create_comment(comments_client, task_id, owner_token, "Resposta", top["id"])
    assert reply["parent_id"] == top["id"]

    nested = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=owner_headers,
        json={"content": "Resposta de resposta", "parent_id": reply["id"]},
    )
    assert nested.status_code == 422

    foreign_parent = await create_comment(
        comments_client, other_task_id, owner_token, "De outro quadro"
    )
    cross_task = await comments_client.post(
        f"/api/v1/boards/tasks/{task_id}/comments",
        headers=owner_headers,
        json={"content": "Pai errado", "parent_id": foreign_parent["id"]},
    )
    assert cross_task.status_code == 404

    cross_task_edit = await comments_client.patch(
        f"/api/v1/boards/tasks/{task_id}/comments/{foreign_parent['id']}",
        headers=owner_headers,
        json={"content": "Edição no quadro errado"},
    )
    assert cross_task_edit.status_code == 404

    listed = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=owner_headers
    )
    assert [item["id"] for item in listed.json()] == [top["id"], reply["id"]]

    deleted = await comments_client.delete(
        f"/api/v1/boards/tasks/{task_id}/comments/{top['id']}", headers=owner_headers
    )
    assert deleted.status_code == 204
    after_delete = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=owner_headers
    )
    assert after_delete.json() == []


@pytest.mark.asyncio
async def test_comentario_expoe_a_origem_opcional(comments_client: AsyncClient):
    from backend.domains.boards.models import TaskComment

    owner_token, _owner = await register_user(comments_client, "origem@example.com", "Dono")
    owner_headers = headers(owner_token)
    _, _, task_id = await create_board_with_task(comments_client, owner_headers)
    humano = await create_comment(comments_client, task_id, owner_token, "Escrito por pessoa")
    assert humano["source"] is None

    async with comments_client.comments_session_factory() as session:
        comentario = await session.get(TaskComment, uuid.UUID(humano["id"]))
        comentario.source = "OpenCode"
        await session.commit()

    listed = await comments_client.get(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=owner_headers
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]["source"] == "OpenCode"


@pytest.mark.asyncio
async def test_apagar_a_tarefa_remove_os_comentarios(comments_client: AsyncClient):
    owner_token, _ = await register_user(comments_client, "dono7@example.com", "Dono")
    owner_headers = headers(owner_token)
    _, _, task_id = await create_board_with_task(comments_client, owner_headers)
    await create_comment(comments_client, task_id, owner_token, "Vai embora")

    deleted = await comments_client.delete(f"/api/v1/boards/tasks/{task_id}", headers=owner_headers)
    assert deleted.status_code == 204

    async with comments_client.comments_session_factory() as session:
        from backend.domains.boards.models import TaskComment

        total = await session.scalar(select(TaskComment.id))
    assert total is None


@pytest.mark.asyncio
async def test_escritas_de_comentario_sao_limitadas_por_conta(comments_client: AsyncClient):
    owner_token, _owner = await register_user(comments_client, "limite@example.com", "Dono")
    owner_headers = headers(owner_token)
    _, _, task_id = await create_board_with_task(comments_client, owner_headers)
    url = f"/api/v1/boards/tasks/{task_id}/comments"

    for indice in range(20):
        created = await comments_client.post(
            url, headers=owner_headers, json={"content": f"Comentário {indice}"}
        )
        assert created.status_code == 201, created.text

    blocked = await comments_client.post(
        url, headers=owner_headers, json={"content": "Além do limite"}
    )
    assert blocked.status_code == 429
    assert "Muitas requisições" in blocked.text
