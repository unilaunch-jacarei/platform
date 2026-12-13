from dataclasses import replace

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.configuracoes.manager import preferencias_manager
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def tarefa_client():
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


async def register(client: AsyncClient, email: str) -> tuple[str, str]:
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
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
    assert user is not None
    return login.json()["access_token"], str(user.id)


async def create_board(client: AsyncClient, token: str) -> dict:
    response = await client.post("/api/v1/boards", headers=auth(token), json={"title": "Projeto"})
    assert response.status_code == 201, response.text
    return response.json()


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
    title: str = "Tarefa da conversa",
    assignee_id: str | None = None,
) -> dict:
    payload: dict[str, str] = {"column_id": column_id, "title": title}
    if assignee_id is not None:
        payload["assignee_id"] = assignee_id
    response = await client.post("/api/v1/boards/tasks", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def comment(
    client: AsyncClient,
    token: str,
    task_id: str,
    content: str,
    parent_id: str | None = None,
) -> dict:
    payload: dict[str, object] = {"content": content}
    if parent_id is not None:
        payload["parent_id"] = parent_id
    response = await client.post(
        f"/api/v1/boards/tasks/{task_id}/comments", headers=auth(token), json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


async def listar(client: AsyncClient, token: str) -> list[dict]:
    response = await client.get("/api/v1/notificacoes", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def configure(client: AsyncClient, email: str, **preferencias) -> None:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        atuais = await preferencias_manager.ler(session, user.id)
        await preferencias_manager.salvar(session, user.id, replace(atuais, **preferencias))


def caminho(board_id: str, task_id: str) -> str:
    return f"/?board={board_id}&task={task_id}"


async def quadro_com_tarefa(
    client: AsyncClient, dono: str, **membros: tuple[str, str]
) -> tuple[dict, dict]:
    """Quadro do dono com uma Tarefa criada por ele e o responsável opcional."""
    board = await create_board(client, dono)
    for _token, user_id in membros.values():
        await add_member(client, dono, board["id"], user_id)
    task = await create_task(
        client,
        dono,
        board["columns"][0]["id"],
        assignee_id=membros.get("responsavel", (None, None))[1],
    )
    return board, task


class TestComentarioDeTopo:
    async def test_comentario_notifica_responsavel_e_criador_da_tarefa(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        responsavel, responsavel_id = await register(client, "responsavel@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        board, task = await quadro_com_tarefa(
            client, dono, responsavel=(responsavel, responsavel_id)
        )
        await add_member(client, dono, board["id"], autor_id)

        await comment(client, autor, task["id"], "Olá, time")

        para_responsavel = await listar(client, responsavel)
        # O comentário entra depois da atribuição feita na criação da Tarefa.
        assert [item["type"] for item in para_responsavel] == ["task_comment", "task_assigned"]
        item = para_responsavel[0]
        assert item["description"] == "Comentou na tarefa “Tarefa da conversa”."
        assert item["path"] == caminho(board["id"], task["id"])
        assert item["actor"]["email"] == "autor@example.com"

        para_dono = await listar(client, dono)
        assert [item["type"] for item in para_dono] == ["task_comment"]
        assert para_dono[0]["path"] == caminho(board["id"], task["id"])

        assert await listar(client, autor) == [], "o autor da ação nunca é notificado"

    async def test_comentario_proprio_nao_notifica(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        board, task = await quadro_com_tarefa(client, dono)

        await comment(client, dono, task["id"], "Feito por mim")

        assert await listar(client, dono) == []
        assert board["id"]


class TestRespostaEMencao:
    async def test_resposta_notifica_o_autor_do_comentario_respondido(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        respondente, respondente_id = await register(client, "respondente@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        await add_member(client, dono, board["id"], respondente_id)
        task = await create_task(client, dono, board["columns"][0]["id"])
        comentario = await comment(client, autor, task["id"], "Alguém revisa?")

        await comment(client, respondente, task["id"], "Eu reviso", comentario["id"])

        para_autor = await listar(client, autor)
        assert [item["type"] for item in para_autor] == ["task_reply"]
        assert para_autor[0]["description"] == (
            "Respondeu ao seu comentário na tarefa “Tarefa da conversa”."
        )
        assert para_autor[0]["path"] == caminho(board["id"], task["id"])
        assert para_autor[0]["actor"]["email"] == "respondente@example.com"

        para_dono = await listar(client, dono)
        assert [item["type"] for item in para_dono] == ["task_comment"], (
            "a resposta não repete o aviso de comentário para o criador"
        )
        assert await listar(client, respondente) == []

    async def test_mencao_notifica_o_membro_mencionado(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        mencionado, mencionado_id = await register(client, "mencionado@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], mencionado_id)
        await add_member(client, dono, board["id"], autor_id)
        task = await create_task(client, dono, board["columns"][0]["id"])

        await comment(client, autor, task["id"], "@mencionado pode olhar isso?")

        para_mencionado = await listar(client, mencionado)
        assert [item["type"] for item in para_mencionado] == ["task_mention"]
        assert para_mencionado[0]["description"] == (
            "Mencionou você na tarefa “Tarefa da conversa”."
        )
        assert para_mencionado[0]["path"] == caminho(board["id"], task["id"])
        assert await listar(client, autor) == []

    async def test_mencao_nao_notifica_quem_nao_e_do_quadro(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        forasteiro, _ = await register(client, "forasteiro@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        task = await create_task(client, dono, board["columns"][0]["id"])

        await comment(client, autor, task["id"], "@forasteiro olha isso")

        assert await listar(client, forasteiro) == []

    async def test_mencao_e_resposta_a_mesma_pessoa_geram_uma_notificacao(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        respondente, respondente_id = await register(client, "respondente@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        await add_member(client, dono, board["id"], respondente_id)
        task = await create_task(client, dono, board["columns"][0]["id"])
        comentario = await comment(client, autor, task["id"], "Primeira mensagem")

        await comment(client, respondente, task["id"], "@autor respondendo aqui", comentario["id"])

        para_autor = await listar(client, autor)
        assert [item["type"] for item in para_autor] == ["task_mention"]


class TestPreferenciasEVisibilidade:
    async def test_grupo_de_tarefas_desligado_impede_nova_notificacao_e_preserva_as_existentes(
        self, tarefa_client
    ):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        task = await create_task(client, dono, board["columns"][0]["id"])
        await comment(client, autor, task["id"], "Primeiro aviso")

        existente = await listar(client, dono)
        assert [item["type"] for item in existente] == ["task_comment"]

        await configure(client, "dono@example.com", notificar_tarefas=False)
        await comment(client, autor, task["id"], "Segundo aviso")

        depois = await listar(client, dono)
        assert [item["id"] for item in depois] == [item["id"] for item in existente], (
            "desligar o grupo impede novas notificações e mantém as antigas"
        )

    async def test_notificacao_de_comentario_some_sem_acesso_ao_quadro(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        leitor, leitor_id = await register(client, "leitor@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        await add_member(client, dono, board["id"], leitor_id, role="viewer")
        task = await create_task(client, dono, board["columns"][0]["id"])
        await comment(client, autor, task["id"], "@leitor dá uma olhada")

        item = (await listar(client, leitor))[0]
        assert item["type"] == "task_mention"

        await remove_member(client, dono, board["id"], leitor_id)

        assert await listar(client, leitor) == []
        resposta = await client.get("/api/v1/notificacoes/contagem", headers=auth(leitor))
        assert resposta.json() == {"unread": 0}
        lida = await client.patch(f"/api/v1/notificacoes/{item['id']}/lida", headers=auth(leitor))
        assert lida.status_code == 404

    async def test_notificacao_de_conversa_some_com_a_tarefa_apagada(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        autor, autor_id = await register(client, "autor@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], autor_id)
        task = await create_task(client, dono, board["columns"][0]["id"])
        await comment(client, autor, task["id"], "Comentário")
        assert len(await listar(client, dono)) == 1

        delete = await client.delete(f"/api/v1/boards/tasks/{task['id']}", headers=auth(dono))
        assert delete.status_code == 204

        assert await listar(client, dono) == []


class TestCaminhoDaTarefa:
    async def test_atribuicao_de_tarefa_abre_o_drawer_pelo_deep_link(self, tarefa_client):
        client = tarefa_client
        dono, _ = await register(client, "dono@example.com")
        membro, membro_id = await register(client, "membro@example.com")
        board = await create_board(client, dono)
        await add_member(client, dono, board["id"], membro_id)
        task = await create_task(client, dono, board["columns"][0]["id"], assignee_id=membro_id)

        item = (await listar(client, membro))[0]

        assert item["type"] == "task_assigned"
        assert item["path"] == caminho(board["id"], task["id"])
