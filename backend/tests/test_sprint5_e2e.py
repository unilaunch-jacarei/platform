"""Fluxo integrado da Sprint 5: Dashboard, Perfil, Notificações e Configurações.

O teste percorre as rotas HTTP na ordem de uso real e verifica as costuras
entre os módulos: a preferência respeitada na geração, a tarefa concluída no
Dashboard e na Notificação, a sessão de horas no resumo e no histórico, a
curtida agregada no contador e a visibilidade recalculada pelo quadro.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pytest import approx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.companion.models import WorkSession
from backend.domains.leads.models import AcademicCourse, CatalogStatus
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"
OUTRA_SENHA = "OutraSenhaRegular123!"

PREFERENCIAS_PADRAO = {
    "tema": "dark",
    "notificar_interacoes": True,
    "notificar_badges": True,
    "notificar_tarefas": True,
}


@pytest_asyncio.fixture
async def sprint5_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
        WORK_SESSION_STALE_SECONDS=300,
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
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register(client: AsyncClient, email: str, nome: str) -> str:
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
    return login.json()["access_token"]


async def user_id_for(client: AsyncClient, email: str) -> str:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


async def seed_approved_course(client: AsyncClient, name: str) -> uuid.UUID:
    """Semeia o catálogo aprovado: a criação do curso não tem rota pública."""
    async with client.session_factory() as session:
        course = AcademicCourse(
            name=name,
            normalized_name=name.casefold(),
            status=CatalogStatus.APPROVED,
        )
        session.add(course)
        await session.commit()
        return course.id


async def create_board(client: AsyncClient, token: str, title: str) -> dict:
    response = await client.post(
        "/api/v1/boards",
        headers=auth(token),
        json={"title": title, "description": "Projeto da validação da Sprint 5"},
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


def column_by_status(board: dict, status: str) -> dict:
    return next(column for column in board["columns"] if column["status"] == status)


async def create_task(client: AsyncClient, token: str, column_id: str, title: str) -> dict:
    response = await client.post(
        "/api/v1/boards/tasks",
        headers=auth(token),
        json={"column_id": column_id, "title": title},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def update_task(client: AsyncClient, token: str, task_id: str, **changes: str) -> dict:
    response = await client.patch(
        f"/api/v1/boards/tasks/{task_id}", headers=auth(token), json=changes
    )
    assert response.status_code == 200, response.text
    return response.json()


async def finish_session(client: AsyncClient, token: str, task_id: str, seconds: int) -> dict:
    """Encerra uma sessão com duração conhecida recuando o início pela semente."""
    started = await client.post(
        "/api/v1/companion/sessions", headers=auth(token), json={"task_id": task_id}
    )
    assert started.status_code == 201, started.text
    session_id = uuid.UUID(started.json()["id"])
    async with client.session_factory() as session:
        work_session = await session.get(WorkSession, session_id)
        assert work_session is not None
        work_session.started_at = datetime.now(UTC) - timedelta(seconds=seconds)
        work_session.last_heartbeat_at = datetime.now(UTC)
        await session.commit()

    stopped = await client.post(
        f"/api/v1/companion/sessions/{session_id}/stop", headers=auth(token)
    )
    assert stopped.status_code == 200, stopped.text
    return stopped.json()


async def save_preferences(client: AsyncClient, token: str, **changes: bool | str) -> dict:
    payload = PREFERENCIAS_PADRAO | changes
    response = await client.put(
        "/api/v1/usuarios/me/preferencias", headers=auth(token), json=payload
    )
    assert response.status_code == 200, response.text
    return response.json()


async def notificacoes(client: AsyncClient, token: str) -> list[dict]:
    response = await client.get("/api/v1/notificacoes", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def unread_count(client: AsyncClient, token: str) -> int:
    response = await client.get("/api/v1/notificacoes/contagem", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()["unread"]


async def dashboard(client: AsyncClient, token: str) -> dict:
    response = await client.get("/api/v1/dashboard", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


async def test_fluxo_completo_da_sprint5(sprint5_client: AsyncClient) -> None:
    client = sprint5_client
    token_a = await register(client, "ana@example.com", "Ana")
    token_b = await register(client, "bruno@example.com", "Bruno")
    token_c = await register(client, "carla@example.com", "Carla")
    b_id = await user_id_for(client, "bruno@example.com")
    c_id = await user_id_for(client, "carla@example.com")

    # Perfil: o curso vem do catálogo aprovado, semeado fora das rotas públicas.
    curso_id = await seed_approved_course(client, "Engenharia de Software")
    vazio = await client.get("/api/v1/usuarios/me/perfil", headers=auth(token_a))
    assert vazio.status_code == 200, vazio.text
    assert vazio.json()["curso"] is None, "a conta nova não tem dados acadêmicos"

    atualizado = await client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token_a),
        json={
            "nome": "Ana Souza",
            "curso_id": str(curso_id),
            "semestre": 5,
            "bio": "Estudante de engenharia de software.",
        },
    )
    assert atualizado.status_code == 200, atualizado.text
    lido = await client.get("/api/v1/usuarios/me/perfil", headers=auth(token_a))
    assert lido.json()["nome"] == "Ana Souza"
    assert lido.json()["curso"] == {"id": str(curso_id), "nome": "Engenharia de Software"}
    assert lido.json()["semestre"] == 5
    assert lido.json()["bio"] == "Estudante de engenharia de software."
    assert lido.json()["email"] == "ana@example.com", "o Perfil lê o e-mail, mas não o altera"

    # Configurações: a leitura sem linha devolve os padrões e a escrita sobrevive.
    padroes = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token_a))
    assert padroes.status_code == 200, padroes.text
    assert padroes.json() == PREFERENCIAS_PADRAO, "conta nova começa com os padrões"

    salvas = await save_preferences(client, token_a, tema="light", notificar_interacoes=False)
    assert salvas == PREFERENCIAS_PADRAO | {"tema": "light", "notificar_interacoes": False}
    relidas = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token_a))
    assert relidas.json() == salvas, "as Configurações persistem e são lidas de volta"

    # Boards: A é proprietária, B entra como membro e C como administradora.
    board = await create_board(client, token_a, "Projeto Sprint 5")
    await add_member(client, token_a, board["id"], b_id)
    await add_member(client, token_a, board["id"], c_id, role="admin")

    tarefa = await create_task(
        client, token_a, column_by_status(board, "backlog")["id"], "Tarefa integrada"
    )
    atribuida = await update_task(client, token_a, tarefa["id"], assignee_id=b_id)
    assert atribuida["assignee_id"] == b_id

    atribuicoes = await notificacoes(client, token_b)
    assert [item["type"] for item in atribuicoes] == ["task_assigned"]
    assert atribuicoes[0]["is_read"] is False
    assert await unread_count(client, token_b) == 1

    # A conclusão muda o Dashboard de B e notifica proprietária e administradora.
    antes = await dashboard(client, token_b)
    assert antes["summary"]["completed_tasks"] == 0, "B ainda não concluiu nenhuma tarefa"
    assert antes["summary"]["hours_total_seconds"] == 0, "B ainda não trabalhou no projeto"

    await update_task(
        client, token_b, tarefa["id"], column_id=column_by_status(board, "done")["id"]
    )

    depois = await dashboard(client, token_b)
    assert depois["summary"]["completed_tasks"] == 1, "a conclusão aparece no Dashboard de B"
    assert depois["summary"]["completed_tasks_week"] == 1
    assert any(
        item["kind"] == "task" and "Tarefa integrada" in item["description"]
        for item in depois["recent_activity"]
    ), "a conclusão também entra na atividade recente"

    da_ana = await notificacoes(client, token_a)
    da_carla = await notificacoes(client, token_c)
    assert [item["type"] for item in da_ana] == ["task_completed"]
    assert da_ana[0]["description"] == "Concluiu a tarefa “Tarefa integrada”."
    assert [item["type"] for item in da_carla] == ["task_completed"]
    assert await unread_count(client, token_b) == 1, "quem concluiu não notifica a si mesmo"

    # Comunidade: preferência desligada impede a Notificação do grupo.
    publicacao = await client.post(
        "/api/v1/posts",
        headers=auth(token_a),
        json={"content": "Publicação da Sprint 5"},
    )
    assert publicacao.status_code == 201, publicacao.text
    post_id = publicacao.json()["id"]

    ignorado = await client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=auth(token_b),
        json={"content": "Comentário sem aviso"},
    )
    assert ignorado.status_code == 201, ignorado.text
    assert await unread_count(client, token_a) == 1, (
        "interações desligadas impedem a notificação de comentário"
    )

    await save_preferences(client, token_a, tema="light", notificar_interacoes=True)

    comentario = await client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=auth(token_b),
        json={"content": "Comentário com aviso"},
    )
    assert comentario.status_code == 201, comentario.text
    curtida_da_b = await client.post(f"/api/v1/posts/{post_id}/like", headers=auth(token_b))
    curtida_da_c = await client.post(f"/api/v1/posts/{post_id}/like", headers=auth(token_c))
    assert curtida_da_b.status_code == 200, curtida_da_b.text
    assert curtida_da_c.status_code == 200, curtida_da_c.text
    assert curtida_da_c.json()["likes_count"] == 2, "a curtida das duas contas é agregada"

    itens = await notificacoes(client, token_a)
    por_tipo = {item["type"]: item for item in itens}
    assert set(por_tipo) == {"task_completed", "comment", "like"}
    assert por_tipo["comment"]["description"] == "Comentou na sua publicação."
    assert por_tipo["like"]["count"] == 2, "a curtida agregada carrega o contador de atores"
    assert await unread_count(client, token_a) == 3

    # Marcar como lida reduz o contador; marcar todas zera o restante.
    marcada = await client.patch(
        f"/api/v1/notificacoes/{por_tipo['like']['id']}/lida", headers=auth(token_a)
    )
    assert marcada.status_code == 200, marcada.text
    assert marcada.json()["is_read"] is True
    assert await unread_count(client, token_a) == 2, "marcar como lida reduz o contador"

    todas = await client.post("/api/v1/notificacoes/lidas", headers=auth(token_a))
    assert todas.status_code == 200, todas.text
    assert todas.json()["marcadas"] == 2
    assert await unread_count(client, token_a) == 0

    # Horas: a sessão encerrada aparece no resumo e no histórico do Perfil.
    em_andamento = await create_task(
        client,
        token_a,
        column_by_status(board, "in_progress")["id"],
        "Trabalho cronometrado",
    )
    await update_task(client, token_a, em_andamento["id"], assignee_id=b_id)
    sessao = await finish_session(client, token_b, em_andamento["id"], 3600)
    assert sessao["duration_seconds"] == approx(3600, abs=10)

    resumo = await client.get("/api/v1/companion/hours/resumo", headers=auth(token_b))
    assert resumo.status_code == 200, resumo.text
    assert resumo.json()["total_duration_seconds"] == approx(3600, abs=10)
    assert resumo.json()["sessions_count"] == 1
    assert resumo.json()["projects"][0]["board_id"] == board["id"]

    historico = await client.get("/api/v1/companion/sessions", headers=auth(token_b))
    assert historico.status_code == 200, historico.text
    [sessao_do_historico] = historico.json()["items"]
    assert sessao_do_historico["task_title"] == "Trabalho cronometrado"
    assert sessao_do_historico["board_title"] == "Projeto Sprint 5"
    assert sessao_do_historico["duration_seconds"] == approx(3600, abs=10)

    # Outra pessoa com sessão encerrada no mesmo intervalo não entra no recorte.
    agora = datetime.now(UTC)
    async with client.session_factory() as session:
        session.add(
            WorkSession(
                board_id=uuid.UUID(board["id"]),
                user_id=uuid.UUID(c_id),
                task_title="Sessão da Carla",
                started_at=agora - timedelta(seconds=1800),
                last_heartbeat_at=agora,
                ended_at=agora,
                duration_seconds=1800,
            )
        )
        await session.commit()

    resumo_isolado = await client.get("/api/v1/companion/hours/resumo", headers=auth(token_b))
    assert resumo_isolado.json()["total_duration_seconds"] == approx(3600, abs=10), (
        "o resumo de B ignora a sessão encerrada de C no mesmo intervalo"
    )
    assert resumo_isolado.json()["sessions_count"] == 1
    historico_isolado = await client.get("/api/v1/companion/sessions", headers=auth(token_b))
    assert [item["task_title"] for item in historico_isolado.json()["items"]] == [
        "Trabalho cronometrado"
    ], "o histórico de B ignora a sessão encerrada de C no mesmo intervalo"

    horas_da_carla = await client.get("/api/v1/companion/hours/resumo", headers=auth(token_c))
    assert horas_da_carla.status_code == 200, horas_da_carla.text
    assert horas_da_carla.json()["total_duration_seconds"] == 1800, (
        "C enxerga apenas a própria sessão"
    )

    com_horas = await dashboard(client, token_b)
    assert com_horas["summary"]["hours_total_seconds"] == approx(3600, abs=10)
    assert com_horas["summary"]["hours_week_seconds"] == approx(3600, abs=10)
    assert sum(point["duration_seconds"] for point in com_horas["weekly_activity"]) == approx(
        3600, abs=10
    ), "o gráfico semanal soma a mesma sessão do resumo"

    # Visibilidade: perder o quadro esconde indicadores e Notificações.
    antes_da_remocao = await dashboard(client, token_c)
    assert antes_da_remocao["summary"]["active_projects"] == 1
    assert await unread_count(client, token_c) == 1

    removida = await client.delete(
        f"/api/v1/boards/{board['id']}/members/{c_id}", headers=auth(token_a)
    )
    assert removida.status_code == 204, removida.text

    depois_da_remocao = await dashboard(client, token_c)
    assert depois_da_remocao["summary"]["active_projects"] == 0
    assert await notificacoes(client, token_c) == []
    assert await unread_count(client, token_c) == 0
    escondida = await client.patch(
        f"/api/v1/notificacoes/{da_carla[0]['id']}/lida", headers=auth(token_c)
    )
    assert escondida.status_code == 404, "a notificação do quadro removido fica inacessível"
    fora_do_quadro = await client.get(f"/api/v1/boards/{board['id']}", headers=auth(token_c))
    assert fora_do_quadro.status_code == 403


async def test_perfil_nao_altera_email_nem_senha(sprint5_client: AsyncClient) -> None:
    client = sprint5_client
    token = await register(client, "perfil@example.com", "Pessoa do Perfil")

    email_no_perfil = await client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"email": "outro@example.com"},
    )
    senha_no_perfil = await client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"password": OUTRA_SENHA},
    )
    assert email_no_perfil.status_code == 422, "o Perfil recusa e-mail"
    assert senha_no_perfil.status_code == 422, "o Perfil recusa senha"

    lido = await client.get("/api/v1/usuarios/me/perfil", headers=auth(token))
    assert lido.json()["email"] == "perfil@example.com"
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": "perfil@example.com", "password": PASSWORD},
    )
    assert login.status_code == 200, "o Perfil não trocou a senha da conta"

    incorreta = await client.put(
        "/api/v1/usuarios/me/senha",
        headers=auth(token),
        json={"senha_atual": "senha-errada", "senha_nova": OUTRA_SENHA},
    )
    assert incorreta.status_code == 400, incorreta.text
    assert incorreta.json()["error"] == "Senha atual incorreta"

    antiga = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": "perfil@example.com", "password": PASSWORD},
    )
    nova = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": "perfil@example.com", "password": OUTRA_SENHA},
    )
    assert antiga.status_code == 200, "a senha atual continua valendo após a recusa"
    assert nova.status_code == 400, "a senha nova não foi aplicada"


async def test_rotas_da_sprint5_exigem_sessao(sprint5_client: AsyncClient) -> None:
    client = sprint5_client
    post_id = uuid.uuid4()
    rotas = [
        ("GET", "/api/v1/dashboard"),
        ("GET", "/api/v1/usuarios/me/perfil"),
        ("PATCH", "/api/v1/usuarios/me/perfil"),
        ("GET", "/api/v1/usuarios/me/preferencias"),
        ("PUT", "/api/v1/usuarios/me/preferencias"),
        ("PUT", "/api/v1/usuarios/me/senha"),
        ("GET", "/api/v1/notificacoes"),
        ("GET", "/api/v1/notificacoes/contagem"),
        ("POST", "/api/v1/notificacoes/lidas"),
        ("PATCH", f"/api/v1/notificacoes/{post_id}/lida"),
        ("GET", "/api/v1/companion/hours/resumo"),
        ("GET", "/api/v1/companion/sessions"),
    ]
    for method, path in rotas:
        response = await client.request(method, path, json={})
        assert response.status_code == 401, f"{method} {path}: {response.status_code}"
