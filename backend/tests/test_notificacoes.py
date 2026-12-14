import uuid
from dataclasses import replace
from types import SimpleNamespace

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.companion.manager import companion_manager
from backend.domains.configuracoes.manager import preferencias_manager
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def notificacao_client():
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


async def register(client: AsyncClient, email: str, *, superuser: bool = False) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    if superuser:
        async with client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == email))
            user.is_superuser = True
            await session.commit()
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


async def configure(client: AsyncClient, email: str, **preferencias) -> None:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        atuais = await preferencias_manager.ler(session, user.id)
        await preferencias_manager.salvar(session, user.id, replace(atuais, **preferencias))


async def create_post(
    client: AsyncClient, token: str, content: str = "Publicação", project_id: str | None = None
) -> dict:
    payload: dict[str, str] = {"content": content}
    if project_id is not None:
        payload["project_id"] = project_id
    response = await client.post("/api/v1/posts", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def create_comment(
    client: AsyncClient, token: str, post_id: str, content: str = "Comentário"
) -> dict:
    response = await client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=auth(token),
        json={"content": content},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def reply_to_comment(
    client: AsyncClient, token: str, post_id: str, comment_id: str, content: str = "Resposta"
) -> dict:
    response = await client.post(
        f"/api/v1/posts/{post_id}/comments/{comment_id}/reply",
        headers=auth(token),
        json={"content": content},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_board(client: AsyncClient, token: str, title: str = "Projeto") -> dict:
    response = await client.post(
        "/api/v1/boards",
        headers=auth(token),
        json={"title": title, "description": "Projeto de teste"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def board_columns(client: AsyncClient, token: str, board_id: str) -> dict[str, dict]:
    response = await client.get(f"/api/v1/boards/{board_id}", headers=auth(token))
    assert response.status_code == 200, response.text
    return {column["status"]: column for column in response.json()["columns"]}


async def add_member(
    client: AsyncClient, token: str, board_id: str, user_id: str, role: str = "member"
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=auth(token),
        json={"user_id": user_id, "role": role},
    )
    assert response.status_code == 201, response.text


async def remove_member(client: AsyncClient, token: str, board_id: str, user_id: str) -> None:
    response = await client.delete(
        f"/api/v1/boards/{board_id}/members/{user_id}", headers=auth(token)
    )
    assert response.status_code == 204, response.text


async def create_task(
    client: AsyncClient,
    token: str,
    column_id: str,
    *,
    title: str = "Tarefa",
    assignee_id: str | None = None,
) -> dict:
    payload: dict[str, str] = {"column_id": column_id, "title": title}
    if assignee_id is not None:
        payload["assignee_id"] = assignee_id
    response = await client.post("/api/v1/boards/tasks", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def update_task(client: AsyncClient, token: str, task_id: str, **changes) -> dict:
    response = await client.patch(
        f"/api/v1/boards/tasks/{task_id}", headers=auth(token), json=changes
    )
    assert response.status_code == 200, response.text
    return response.json()


async def list_notificacoes(client: AsyncClient, token: str, **params) -> dict:
    response = await client.get("/api/v1/notificacoes", headers=auth(token), params=params)
    assert response.status_code == 200, response.text
    return response.json()


async def unread_count(client: AsyncClient, token: str) -> int:
    response = await client.get("/api/v1/notificacoes/contagem", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()["unread"]


async def mark_read(client: AsyncClient, token: str, notificacao_id: str) -> dict:
    response = await client.patch(
        f"/api/v1/notificacoes/{notificacao_id}/lida", headers=auth(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


MERIT_BADGE = {
    "name": "Mentor do Semestre",
    "description": "Ajudou a turma além do esperado",
    "grant_type": "merit",
}

AUTOMATIC_BADGE = {
    "name": "Maratonista",
    "description": "Uma hora trabalhada",
    "icon": "⏱️",
    "grant_type": "automatic",
    "criteria_type": "hours_worked",
    "criteria_value": 1,
}


async def create_badge(client: AsyncClient, token: str, payload: dict) -> dict:
    response = await client.post("/api/v1/badges", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def award_badge(
    client: AsyncClient, token: str, badge_id: str, user_id: str, justification: str | None = None
) -> dict:
    payload: dict[str, str] = {"user_id": user_id}
    if justification is not None:
        payload["justification"] = justification
    response = await client.post(
        f"/api/v1/badges/{badge_id}/conceder", headers=auth(token), json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestAutenticacao:
    async def test_rotas_exigem_sessao(self, notificacao_client):
        client = notificacao_client
        notificacao_id = uuid.uuid4()

        listagem = await client.get("/api/v1/notificacoes")
        contagem = await client.get("/api/v1/notificacoes/contagem")
        lida = await client.patch(f"/api/v1/notificacoes/{notificacao_id}/lida")
        todas = await client.post("/api/v1/notificacoes/lidas")

        assert listagem.status_code == 401
        assert contagem.status_code == 401
        assert lida.status_code == 401
        assert todas.status_code == 401


class TestListagem:
    async def test_lista_vazia(self, notificacao_client):
        token = await register(notificacao_client, "autor@example.com")

        page = await list_notificacoes(notificacao_client, token)

        assert page == {"items": [], "next_cursor": None, "has_more": False}

    async def test_comentario_notifica_o_autor_da_publicacao(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        autor_id = await user_id_for(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        comentarista_id = await user_id_for(client, "comentarista@example.com")
        post = await create_post(client, autor)
        await create_comment(client, comentarista, post["id"], "Que legal")

        page = await list_notificacoes(client, autor)

        assert page["has_more"] is False
        assert len(page["items"]) == 1
        item = page["items"][0]
        assert item["type"] == "comment"
        assert item["description"] == "Comentou na sua publicação."
        assert item["actor"] == {
            "id": comentarista_id,
            "nome": "comentarista",
            "email": "comentarista@example.com",
            "imagem": None,
        }
        assert item["count"] == 1
        assert item["path"] == "/comunidade"
        assert item["is_read"] is False
        assert item["read_at"] is None
        assert item["created_at"]
        assert autor_id != comentarista_id

        assert await list_notificacoes(client, comentarista) == {
            "items": [],
            "next_cursor": None,
            "has_more": False,
        }

    async def test_comentario_proprio_nao_notifica(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        post = await create_post(client, autor)

        await create_comment(client, autor, post["id"])

        assert (await list_notificacoes(client, autor))["items"] == []

    async def test_resposta_notifica_o_autor_do_comentario(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        respondente = await register(client, "respondente@example.com")
        post = await create_post(client, autor)
        comentario = await create_comment(client, comentarista, post["id"])

        await reply_to_comment(client, respondente, post["id"], comentario["id"], "Concordo")

        page = await list_notificacoes(client, comentarista)
        assert [item["type"] for item in page["items"]] == ["reply"]
        assert page["items"][0]["description"] == "Respondeu ao seu comentário."
        assert page["items"][0]["actor"]["email"] == "respondente@example.com"

        do_autor = await list_notificacoes(client, autor)
        assert [item["type"] for item in do_autor["items"]] == ["comment"]

    async def test_resposta_propria_nao_notifica(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)
        comentario = await create_comment(client, comentarista, post["id"])

        await reply_to_comment(client, comentarista, post["id"], comentario["id"])

        assert (await list_notificacoes(client, comentarista))["items"] == []

    async def test_curtida_notifica_o_autor_da_publicacao(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        curtidor = await register(client, "curtidor@example.com")
        post = await create_post(client, autor)

        response = await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(curtidor))
        assert response.status_code == 200, response.text

        page = await list_notificacoes(client, autor)
        assert [item["type"] for item in page["items"]] == ["like"]
        assert page["items"][0]["description"] == "Curtiu a sua publicação."
        assert page["items"][0]["path"] == "/comunidade"
        assert page["items"][0]["count"] == 1
        assert page["items"][0]["actor"]["email"] == "curtidor@example.com"

    async def test_curtidas_agregam_por_destinatario_e_publicacao(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        primeiro = await register(client, "primeiro@example.com")
        segundo = await register(client, "segundo@example.com")
        post = await create_post(client, autor)

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(primeiro))
        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(segundo))

        page = await list_notificacoes(client, autor)
        assert len(page["items"]) == 1
        item = page["items"][0]
        assert item["type"] == "like"
        assert item["count"] == 2
        assert item["actor"]["email"] == "segundo@example.com"

    async def test_curtida_propria_nao_notifica(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        post = await create_post(client, autor)

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(autor))

        assert (await list_notificacoes(client, autor))["items"] == []

    async def test_curtida_repetida_nao_duplica(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        curtidor = await register(client, "curtidor@example.com")
        post = await create_post(client, autor)

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(curtidor))
        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(curtidor))

        page = await list_notificacoes(client, autor)
        assert len(page["items"]) == 1
        assert page["items"][0]["count"] == 1

    async def test_descurtir_nao_apaga_a_notificacao(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        curtidor = await register(client, "curtidor@example.com")
        post = await create_post(client, autor)

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(curtidor))
        await client.delete(f"/api/v1/posts/{post['id']}/like", headers=auth(curtidor))

        page = await list_notificacoes(client, autor)
        assert len(page["items"]) == 1
        assert page["items"][0]["count"] == 1

    async def test_curtida_nova_volta_a_marcar_como_nao_lida(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        primeiro = await register(client, "primeiro@example.com")
        segundo = await register(client, "segundo@example.com")
        post = await create_post(client, autor)
        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(primeiro))
        item = (await list_notificacoes(client, autor))["items"][0]
        await mark_read(client, autor, item["id"])

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(segundo))

        atualizado = (await list_notificacoes(client, autor))["items"][0]
        assert atualizado["id"] == item["id"]
        assert atualizado["count"] == 2
        assert atualizado["is_read"] is False
        assert atualizado["actor"]["email"] == "segundo@example.com"

    async def test_curtida_agregada_respeita_grupo_desligado(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        primeiro = await register(client, "primeiro@example.com")
        segundo = await register(client, "segundo@example.com")
        post = await create_post(client, autor)
        outro_post = await create_post(client, autor, content="Outra publicação")
        await configure(client, "autor@example.com", notificar_interacoes=False)

        await client.post(f"/api/v1/posts/{outro_post['id']}/like", headers=auth(primeiro))
        assert (await list_notificacoes(client, autor))["items"] == [], (
            "interações desligadas não criam notificação de curtida"
        )

        await configure(client, "autor@example.com", notificar_interacoes=True)
        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(primeiro))
        item = (await list_notificacoes(client, autor))["items"][0]
        await mark_read(client, autor, item["id"])
        await configure(client, "autor@example.com", notificar_interacoes=False)

        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(segundo))

        atualizado = (await list_notificacoes(client, autor))["items"][0]
        assert atualizado["count"] == 1
        assert atualizado["is_read"] is True, "interações desligadas não reabrem a notificação"


class TestConquistas:
    async def test_concessao_manual_notifica_o_contemplado(self, notificacao_client):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        contemplado = await register(client, "contemplado@example.com")
        contemplado_id = await user_id_for(client, "contemplado@example.com")
        badge = await create_badge(client, moderador, MERIT_BADGE)

        await award_badge(client, moderador, badge["id"], contemplado_id, "Ajudou a turma")

        page = await list_notificacoes(client, contemplado)
        assert [item["type"] for item in page["items"]] == ["badge"]
        item = page["items"][0]
        assert item["description"] == "Você recebeu a conquista “Mentor do Semestre”."
        assert item["path"] == "/conquistas"
        assert item["actor"]["email"] == "moderador@example.com"
        assert (await list_notificacoes(client, moderador))["items"] == []

    async def test_concessao_a_si_mesmo_nao_notifica(self, notificacao_client):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        moderador_id = await user_id_for(client, "moderador@example.com")
        badge = await create_badge(client, moderador, MERIT_BADGE)

        await award_badge(client, moderador, badge["id"], moderador_id, "Autoavaliação")

        assert (await list_notificacoes(client, moderador))["items"] == []

    async def test_concessao_automatica_notifica_uma_vez(self, notificacao_client, monkeypatch):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        membro = await register(client, "membro@example.com")
        await create_badge(client, moderador, AUTOMATIC_BADGE)

        async def user_hours(_session, _user):
            return [SimpleNamespace(board_id=uuid.uuid4(), total_duration_seconds=3600)]

        monkeypatch.setattr(companion_manager, "user_hours", user_hours)
        primeira = await client.post("/api/v1/badges/me/progresso", headers=auth(membro))
        segunda = await client.post("/api/v1/badges/me/progresso", headers=auth(membro))

        assert primeira.status_code == 200, primeira.text
        assert segunda.status_code == 200, segunda.text
        page = await list_notificacoes(client, membro)
        assert [item["type"] for item in page["items"]] == ["badge"]
        assert page["items"][0]["description"] == "Você recebeu a conquista “Maratonista”."
        assert page["items"][0]["actor"] is None


class TestTarefas:
    async def test_tarefa_atribuida_notifica_o_responsavel(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])

        tarefa = await create_task(client, dono, colunas["backlog"]["id"], title="Revisar PR")
        await update_task(client, dono, tarefa["id"], assignee_id=membro_id)

        page = await list_notificacoes(client, membro)
        assert [item["type"] for item in page["items"]] == ["task_assigned"]
        item = page["items"][0]
        assert item["description"] == "Atribuiu a tarefa “Revisar PR” a você."
        assert item["path"] == f"/?board={board['id']}&task={tarefa['id']}"
        assert item["actor"]["email"] == "dono@example.com"

    async def test_tarefa_criada_com_responsavel_notifica(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])

        await create_task(
            client, dono, colunas["backlog"]["id"], title="Escrever testes", assignee_id=membro_id
        )

        page = await list_notificacoes(client, membro)
        assert [item["type"] for item in page["items"]] == ["task_assigned"]

    async def test_atribuicao_propria_nao_notifica(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        dono_id = await user_id_for(client, "dono@example.com")
        board = await create_board(client, dono)
        colunas = await board_columns(client, dono, board["id"])

        await create_task(
            client, dono, colunas["backlog"]["id"], title="Minha tarefa", assignee_id=dono_id
        )

        assert (await list_notificacoes(client, dono))["items"] == []

    async def test_tarefa_concluida_notifica_proprietario_e_administradores(
        self, notificacao_client
    ):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        admin = await register(client, "admin@example.com")
        admin_id = await user_id_for(client, "admin@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], admin_id, role="admin")
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        tarefa = await create_task(client, dono, colunas["backlog"]["id"], title="Fechar sprint")

        await update_task(client, membro, tarefa["id"], column_id=colunas["done"]["id"])

        for token in (dono, admin):
            page = await list_notificacoes(client, token)
            assert [item["type"] for item in page["items"]] == ["task_completed"]
            assert page["items"][0]["description"] == "Concluiu a tarefa “Fechar sprint”."
            assert page["items"][0]["path"] == f"/?board={board['id']}&task={tarefa['id']}"
            assert page["items"][0]["actor"]["email"] == "membro@example.com"
        assert (await list_notificacoes(client, membro))["items"] == []

    async def test_conclusao_nao_notifica_quem_concluiu(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        admins = await register(client, "admin@example.com")
        admin_id = await user_id_for(client, "admin@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], admin_id, role="admin")
        colunas = await board_columns(client, dono, board["id"])
        tarefa = await create_task(client, dono, colunas["backlog"]["id"])

        await update_task(client, dono, tarefa["id"], column_id=colunas["done"]["id"])

        assert (await list_notificacoes(client, dono))["items"] == []
        assert [item["type"] for item in (await list_notificacoes(client, admins))["items"]] == [
            "task_completed"
        ]

    async def test_tarefa_criada_na_coluna_concluida_notifica_proprietario_e_administradores(
        self, notificacao_client
    ):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        admin = await register(client, "admin@example.com")
        admin_id = await user_id_for(client, "admin@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], admin_id, role="admin")
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])

        await create_task(
            client,
            membro,
            colunas["done"]["id"],
            title="Entrega direta",
            assignee_id=membro_id,
        )

        for token in (dono, admin):
            page = await list_notificacoes(client, token)
            assert [item["type"] for item in page["items"]] == ["task_completed"]
            assert page["items"][0]["description"] == "Concluiu a tarefa “Entrega direta”."
            assert page["items"][0]["actor"]["email"] == "membro@example.com"
        assert (await list_notificacoes(client, membro))["items"] == []

    async def test_mudar_coluna_para_concluida_notifica_proprietario_e_administradores(
        self, notificacao_client
    ):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        dono = await register(client, "dono@example.com")
        admin = await register(client, "admin@example.com")
        admin_id = await user_id_for(client, "admin@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], admin_id, role="admin")
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        await create_task(
            client,
            dono,
            colunas["in_progress"]["id"],
            title="Mover junto",
            assignee_id=membro_id,
        )

        resposta = await client.patch(
            f"/api/v1/boards/columns/{colunas['in_progress']['id']}",
            headers=auth(moderador),
            json={"status": "done"},
        )
        assert resposta.status_code == 200, resposta.text

        for token in (dono, admin):
            page = await list_notificacoes(client, token)
            assert [item["type"] for item in page["items"]] == ["task_completed"]
            assert page["items"][0]["description"] == "Concluiu a tarefa “Mover junto”."
            assert page["items"][0]["actor"]["email"] == "moderador@example.com"
        assert [item["type"] for item in (await list_notificacoes(client, membro))["items"]] == [
            "task_assigned"
        ], "quem só recebeu a atribuição não recebe a conclusão da coluna"

        await client.patch(
            f"/api/v1/boards/columns/{colunas['in_progress']['id']}",
            headers=auth(moderador),
            json={"status": "in_progress"},
        )
        await client.patch(
            f"/api/v1/boards/columns/{colunas['in_progress']['id']}",
            headers=auth(moderador),
            json={"status": "done"},
        )

        for token in (dono, admin):
            assert len((await list_notificacoes(client, token))["items"]) == 1

    async def test_repetir_atribuicao_nao_duplica(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        tarefa = await create_task(client, dono, colunas["backlog"]["id"])

        await update_task(client, dono, tarefa["id"], assignee_id=membro_id)
        await update_task(client, dono, tarefa["id"], assignee_id=membro_id)

        page = await list_notificacoes(client, membro)
        assert len(page["items"]) == 1

    async def test_reconcluir_a_mesma_tarefa_nao_duplica(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        admin = await register(client, "admin@example.com")
        admin_id = await user_id_for(client, "admin@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], admin_id, role="admin")
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        tarefa = await create_task(client, dono, colunas["backlog"]["id"], title="Ciclo")

        await update_task(client, membro, tarefa["id"], column_id=colunas["done"]["id"])
        await update_task(client, membro, tarefa["id"], column_id=colunas["backlog"]["id"])
        await update_task(client, membro, tarefa["id"], column_id=colunas["done"]["id"])

        for token in (dono, admin):
            assert len((await list_notificacoes(client, token))["items"]) == 1


class TestPreferencias:
    async def test_grupo_de_interacoes_desligado_impede_notificacao(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        await configure(client, "autor@example.com", notificar_interacoes=False)
        post = await create_post(client, autor)

        await create_comment(client, comentarista, post["id"])

        assert (await list_notificacoes(client, autor))["items"] == []

    async def test_grupo_de_conquistas_desligado_impede_notificacao(self, notificacao_client):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        contemplado = await register(client, "contemplado@example.com")
        contemplado_id = await user_id_for(client, "contemplado@example.com")
        await configure(client, "contemplado@example.com", notificar_badges=False)
        badge = await create_badge(client, moderador, MERIT_BADGE)

        await award_badge(client, moderador, badge["id"], contemplado_id, "Ajudou a turma")

        assert (await list_notificacoes(client, contemplado))["items"] == []

    async def test_grupo_de_tarefas_desligado_impede_notificacao(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        await configure(client, "membro@example.com", notificar_tarefas=False)
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])

        await create_task(
            client, dono, colunas["backlog"]["id"], title="Sem aviso", assignee_id=membro_id
        )

        assert (await list_notificacoes(client, membro))["items"] == []

    async def test_sem_linha_salva_mantem_grupos_ligados(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)

        await create_comment(client, comentarista, post["id"])

        assert len((await list_notificacoes(client, autor))["items"]) == 1


class TestContagem:
    async def test_conta_apenas_as_nao_lidas_do_destinatario(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        outro = await register(client, "outro@example.com")
        primeiro = await register(client, "primeiro@example.com")
        segundo = await register(client, "segundo@example.com")
        post = await create_post(client, autor)
        await create_comment(client, primeiro, post["id"])
        await create_comment(client, segundo, post["id"])
        post_do_outro = await create_post(client, outro, "Outra publicação")
        await create_comment(client, primeiro, post_do_outro["id"])

        assert await unread_count(client, autor) == 2
        assert await unread_count(client, outro) == 1

        item = (await list_notificacoes(client, autor))["items"][0]
        await mark_read(client, autor, item["id"])

        assert await unread_count(client, autor) == 1
        assert await unread_count(client, outro) == 1


class TestMarcarLida:
    async def test_marca_uma_notificacao_como_lida(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)
        await create_comment(client, comentarista, post["id"])
        item = (await list_notificacoes(client, autor))["items"][0]

        marcada = await mark_read(client, autor, item["id"])

        assert marcada["is_read"] is True
        assert marcada["read_at"] is not None
        assert (await list_notificacoes(client, autor))["items"][0]["is_read"] is True

    async def test_marcar_notificacao_alheia_retorna_404(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        estranho = await register(client, "estranho@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)
        await create_comment(client, comentarista, post["id"])
        item = (await list_notificacoes(client, autor))["items"][0]

        response = await client.patch(
            f"/api/v1/notificacoes/{item['id']}/lida", headers=auth(estranho)
        )

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
        assert (await list_notificacoes(client, autor))["items"][0]["is_read"] is False

    async def test_marcar_todas_como_lidas(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        outro = await register(client, "outro@example.com")
        post = await create_post(client, autor)
        await create_comment(client, comentarista, post["id"])
        await create_comment(client, outro, post["id"])

        response = await client.post("/api/v1/notificacoes/lidas", headers=auth(autor))

        assert response.status_code == 200, response.text
        assert response.json() == {"marcadas": 2}
        assert await unread_count(client, autor) == 0
        itens = (await list_notificacoes(client, autor))["items"]
        assert all(item["is_read"] is True for item in itens)

    async def test_marcar_todas_nao_afeta_outro_destinatario(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        outro = await register(client, "outro@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)
        post_do_outro = await create_post(client, outro, "Outra publicação")
        await create_comment(client, comentarista, post["id"])
        await create_comment(client, comentarista, post_do_outro["id"])

        await client.post("/api/v1/notificacoes/lidas", headers=auth(autor))

        assert await unread_count(client, outro) == 1


class TestPaginacao:
    async def test_pagina_por_cursor(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        for indice in range(3):
            post = await create_post(client, autor, f"Publicação {indice}")
            await create_comment(client, comentarista, post["id"], f"Comentário {indice}")

        primeira = await list_notificacoes(client, autor, limit=2)
        assert len(primeira["items"]) == 2
        assert primeira["has_more"] is True
        assert primeira["next_cursor"]

        segunda = await list_notificacoes(client, autor, limit=2, cursor=primeira["next_cursor"])
        assert len(segunda["items"]) == 1
        assert segunda["has_more"] is False
        assert segunda["next_cursor"] is None
        assert {item["id"] for item in primeira["items"]}.isdisjoint(
            {item["id"] for item in segunda["items"]}
        )

    async def test_limit_fora_do_intervalo_retorna_422(self, notificacao_client):
        client = notificacao_client
        token = await register(client, "autor@example.com")

        zero = await client.get("/api/v1/notificacoes?limit=0", headers=auth(token))
        demais = await client.get("/api/v1/notificacoes?limit=51", headers=auth(token))

        assert zero.status_code == 422
        assert demais.status_code == 422

    async def test_cursor_invalido_retorna_422(self, notificacao_client):
        client = notificacao_client
        token = await register(client, "autor@example.com")

        response = await client.get("/api/v1/notificacoes?cursor=invalido", headers=auth(token))

        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"


class TestVisibilidade:
    async def test_notificacao_de_quadro_some_sem_acesso(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        await create_task(
            client, dono, colunas["backlog"]["id"], title="Sumir", assignee_id=membro_id
        )
        item = (await list_notificacoes(client, membro))["items"][0]
        assert await unread_count(client, membro) == 1

        await remove_member(client, dono, board["id"], membro_id)

        assert (await list_notificacoes(client, membro))["items"] == []
        assert await unread_count(client, membro) == 0
        lida = await client.patch(f"/api/v1/notificacoes/{item['id']}/lida", headers=auth(membro))
        assert lida.status_code == 404

    async def test_notificacao_de_publicacao_some_sem_acesso(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        post = await create_post(client, dono, "Só do projeto", board["id"])
        await create_comment(client, membro, post["id"])
        assert len((await list_notificacoes(client, dono))["items"]) == 1

        await remove_member(client, dono, board["id"], membro_id)

        # O dono do quadro continua vendo a publicação e a notificação.
        assert len((await list_notificacoes(client, dono))["items"]) == 1

    async def test_notificacao_de_publicacao_vai_embora_com_o_acesso_do_destinatario(
        self, notificacao_client
    ):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        autor = await register(client, "autor@example.com")
        autor_id = await user_id_for(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        comentarista_id = await user_id_for(client, "comentarista@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        await add_member(client, dono, board["id"], comentarista_id)
        post = await create_post(client, autor, "Publicação do projeto", board["id"])
        await create_comment(client, comentarista, post["id"])
        assert len((await list_notificacoes(client, autor))["items"]) == 1

        await remove_member(client, dono, board["id"], autor_id)

        assert (await list_notificacoes(client, autor))["items"] == []
        assert await unread_count(client, autor) == 0

    async def test_notificacao_de_publicacao_apagada_some(self, notificacao_client):
        client = notificacao_client
        autor = await register(client, "autor@example.com")
        comentarista = await register(client, "comentarista@example.com")
        post = await create_post(client, autor)
        await create_comment(client, comentarista, post["id"])

        delete = await client.delete(f"/api/v1/posts/{post['id']}", headers=auth(autor))
        assert delete.status_code == 204

        assert (await list_notificacoes(client, autor))["items"] == []
        assert await unread_count(client, autor) == 0

    async def test_notificacao_de_tarefa_apagada_some(self, notificacao_client):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])
        tarefa = await create_task(
            client, dono, colunas["backlog"]["id"], title="Apagar", assignee_id=membro_id
        )

        delete = await client.delete(f"/api/v1/boards/tasks/{tarefa['id']}", headers=auth(dono))
        assert delete.status_code == 204

        assert (await list_notificacoes(client, membro))["items"] == []

    async def test_notificacao_de_conquista_revogada_some(self, notificacao_client):
        client = notificacao_client
        moderador = await register(client, "moderador@example.com", superuser=True)
        contemplado = await register(client, "contemplado@example.com")
        contemplado_id = await user_id_for(client, "contemplado@example.com")
        badge = await create_badge(client, moderador, MERIT_BADGE)
        await award_badge(client, moderador, badge["id"], contemplado_id, "Ajudou a turma")
        assert len((await list_notificacoes(client, contemplado))["items"]) == 1

        delete = await client.delete(f"/api/v1/badges/{badge['id']}", headers=auth(moderador))
        assert delete.status_code == 204

        assert (await list_notificacoes(client, contemplado))["items"] == []


class TestFluxoIntegrado:
    async def test_notificacoes_de_varios_eventos_aparecem_para_cada_destinatario(
        self, notificacao_client
    ):
        client = notificacao_client
        dono = await register(client, "dono@example.com")
        membro = await register(client, "membro@example.com")
        membro_id = await user_id_for(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        colunas = await board_columns(client, dono, board["id"])

        post = await create_post(client, dono, "Bem-vindos", board["id"])
        await create_comment(client, membro, post["id"], "Obrigado")
        await client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(membro))
        tarefa = await create_task(
            client, dono, colunas["backlog"]["id"], title="Entregar", assignee_id=membro_id
        )
        await update_task(client, dono, tarefa["id"], column_id=colunas["done"]["id"])

        do_dono = await list_notificacoes(client, dono)
        assert sorted(item["type"] for item in do_dono["items"]) == [
            "comment",
            "like",
        ]
        assert await unread_count(client, dono) == 2

        await client.post("/api/v1/notificacoes/lidas", headers=auth(dono))
        assert await unread_count(client, dono) == 0

        assert [item["type"] for item in (await list_notificacoes(client, membro))["items"]] == [
            "task_assigned"
        ]
