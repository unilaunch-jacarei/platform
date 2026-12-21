import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.badges.models import Badge, BadgeGrantType, UserBadge
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
    BoardRole,
    EstadoProjeto,
    Task,
    TaskAuditLog,
)
from backend.domains.companion.models import WorkSession
from backend.domains.loja.models import SEED_COSMETICOS, Cosmetico, UsuarioEquipamento
from backend.domains.ponto.models import TimeEntry
from backend.domains.usuarios.models import PapelConta, User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "PerfilTestPassword123!"


@pytest_asyncio.fixture
async def perfil_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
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
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register_user(
    client: AsyncClient,
    email: str,
    nome: str,
    papel_conta: str = PapelConta.DESENVOLVEDOR.value,
    *,
    superuser: bool = False,
) -> tuple[str, uuid.UUID]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": nome, "papel_conta": papel_conta},
    )
    assert response.status_code == 201, response.text
    user_id = uuid.UUID(response.json()["id"])
    if superuser:
        async with client.session_factory() as session:
            user = await session.scalar(select(User).where(User.id == user_id))
            user.is_superuser = True
            await session.commit()
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"], user_id


async def test_perfil_exige_autenticacao(perfil_client):
    response = await perfil_client.get(f"/api/v1/usuarios/{uuid.uuid4()}/perfil")
    assert response.status_code == 401


async def test_perfil_usuario_inexistente_ou_inativo_retorna_404(perfil_client):
    viewer_token, _ = await register_user(perfil_client, "viewer@example.com", "Viewer")
    _, inactive_id = await register_user(perfil_client, "inactive@example.com", "Inativo")

    missing = await perfil_client.get(
        f"/api/v1/usuarios/{uuid.uuid4()}/perfil", headers=auth(viewer_token)
    )
    assert missing.status_code == 404

    async with perfil_client.session_factory() as session:
        user = await session.get(User, inactive_id)
        user.is_active = False
        await session.commit()

    inactive = await perfil_client.get(
        f"/api/v1/usuarios/{inactive_id}/perfil", headers=auth(viewer_token)
    )
    assert inactive.status_code == 404


async def test_perfil_nunca_expoe_email_e_separa_tempos_e_projetos_visiveis(perfil_client):
    gerente_token, gerente_id = await register_user(
        perfil_client, "gerente@example.com", "Ana Gerente", PapelConta.GERENTE.value
    )
    colega_token, colega_id = await register_user(
        perfil_client, "colega@example.com", "Beto Colega"
    )
    estranho_token, _ = await register_user(
        perfil_client, "estranho@example.com", "Caio Estranho"
    )

    now = datetime.now(UTC)
    async with perfil_client.session_factory() as session:
        # Projeto compartilhado (lançado por Ana)
        board_shared = Board(
            title="Portal ONG",
            description="Site institucional",
            estado=EstadoProjeto.EM_ANDAMENTO.value,
            owner_id=gerente_id,
        )
        # Projeto privado (somente Ana)
        board_private = Board(
            title="Roadmap Interno",
            estado=EstadoProjeto.CONTRATANDO.value,
            owner_id=gerente_id,
        )
        session.add_all([board_shared, board_private])
        await session.flush()

        session.add(
            BoardMember(board_id=board_shared.id, user_id=colega_id, role=BoardRole.MEMBER.value)
        )

        col_todo = BoardColumn(
            board_id=board_shared.id,
            name="Backlog",
            status=BoardColumnStatus.BACKLOG.value,
            position=0,
        )
        col_done = BoardColumn(
            board_id=board_shared.id,
            name="Concluído",
            status=BoardColumnStatus.DONE.value,
            position=1,
        )
        col_priv = BoardColumn(
            board_id=board_private.id,
            name="Backlog",
            status=BoardColumnStatus.BACKLOG.value,
            position=0,
        )
        session.add_all([col_todo, col_done, col_priv])
        await session.flush()

        t_done = Task(column_id=col_done.id, title="Setup CI", assignee_id=gerente_id, position=0)
        t_todo = Task(column_id=col_todo.id, title="Docs", assignee_id=gerente_id, position=0)
        t_priv = Task(column_id=col_priv.id, title="Segredo", assignee_id=gerente_id, position=0)
        session.add_all([t_done, t_todo, t_priv])
        await session.flush()

        session.add_all(
            [
                TaskAuditLog(
                    task_id=t_done.id,
                    task_title=t_done.title,
                    user_id=gerente_id,
                    action="moved",
                    changes="Em andamento -> Concluído",
                    created_at=now - timedelta(minutes=10),
                ),
                TaskAuditLog(
                    task_id=t_priv.id,
                    task_title=t_priv.title,
                    user_id=gerente_id,
                    action="created",
                    created_at=now - timedelta(minutes=5),
                ),
                TimeEntry(
                    user_id=gerente_id,
                    board_id=board_shared.id,
                    started_at=now - timedelta(hours=2),
                    ended_at=now - timedelta(hours=1),
                    duration_seconds=3600,
                ),
                WorkSession(
                    task_id=t_done.id,
                    board_id=board_shared.id,
                    user_id=gerente_id,
                    task_title=t_done.title,
                    started_at=now - timedelta(minutes=90),
                    last_heartbeat_at=now - timedelta(minutes=45),
                    ended_at=now - timedelta(minutes=45),
                    duration_seconds=1800,
                ),
                TimeEntry(
                    user_id=gerente_id,
                    board_id=board_private.id,
                    started_at=now - timedelta(hours=4),
                    ended_at=now - timedelta(hours=3),
                    duration_seconds=3600,
                ),
            ]
        )

        badge = Badge(
            name="Pioneira",
            description="Lançou o primeiro Projeto",
            icon="sparkles",
            grant_type=BadgeGrantType.MERIT.value,
        )
        session.add(badge)
        await session.flush()
        session.add(
            UserBadge(badge_id=badge.id, user_id=gerente_id, justification="Liderança exemplar")
        )
        await session.commit()

    # Colega segue Ana
    follow = await perfil_client.post(
        f"/api/v1/usuarios/{gerente_id}/seguir", headers=auth(colega_token)
    )
    assert follow.status_code == 200

    # Colega consulta perfil de Ana
    resp_colega = await perfil_client.get(
        f"/api/v1/usuarios/{gerente_id}/perfil", headers=auth(colega_token)
    )
    assert resp_colega.status_code == 200, resp_colega.text
    assert "gerente@example.com" not in resp_colega.text
    assert "email" not in resp_colega.json()

    body = resp_colega.json()
    assert body["id"] == str(gerente_id)
    assert body["nome"] == "Ana Gerente"
    assert body["papel_conta"] == "gerente"
    assert body["vinculo"] == {"seguindo": True, "me_segue": False, "colegas": True}
    assert body["contadores"]["seguidores"] == 1
    assert body["contadores"]["seguindo"] == 0
    assert body["contadores"]["projetos"] == 1
    assert body["contadores"]["entregas_concluidas"] == 1

    # Apenas o projeto compartilhado aparece para o colega
    assert len(body["projetos"]) == 1
    assert body["projetos"][0]["title"] == "Portal ONG"
    assert body["projetos"][0]["is_lancado"] is True
    assert body["projetos"][0]["task_count"] == 2
    assert body["projetos"][0]["done_count"] == 1
    assert body["projetos"][0]["progress"] == 50

    # Ponto e Companion separados (ADR 0001) — sem contar horas do projeto privado
    assert body["resumo_tempo"] == {"ponto_seconds": 3600, "companion_seconds": 1800}

    # Badges presentes e sem e-mail
    assert len(body["badges"]) == 1
    assert body["badges"][0]["badge"]["name"] == "Pioneira"
    assert body["badges"][0]["user"] is None

    # Atividade só do projeto compartilhado
    assert all(item["board_title"] == "Portal ONG" for item in body["atividade_recente"])
    assert "Segredo" not in resp_colega.text

    # Estranho não vê projeto privado nem compartilhado nem atividade privada
    resp_estranho = await perfil_client.get(
        f"/api/v1/usuarios/{gerente_id}/perfil", headers=auth(estranho_token)
    )
    assert resp_estranho.status_code == 200
    assert "gerente@example.com" not in resp_estranho.text
    estranho_body = resp_estranho.json()
    assert estranho_body["projetos"] == []
    assert estranho_body["atividade_recente"] == []
    assert estranho_body["resumo_tempo"] == {"ponto_seconds": 0, "companion_seconds": 0}
    assert estranho_body["vinculo"] == {"seguindo": False, "me_segue": False, "colegas": False}
    assert estranho_body["presenca"]["ativo"] is False
    assert estranho_body["presenca"]["estado"] == "offline"

    # Próprio perfil vê ambos os projetos, mas ainda sem email neste endpoint
    resp_self = await perfil_client.get(
        f"/api/v1/usuarios/{gerente_id}/perfil", headers=auth(gerente_token)
    )
    assert resp_self.status_code == 200
    assert "gerente@example.com" not in resp_self.text
    self_body = resp_self.json()
    assert self_body["contadores"]["projetos"] == 2
    assert self_body["vinculo"] == {"seguindo": False, "me_segue": False, "colegas": False}
    assert self_body["resumo_tempo"] == {"ponto_seconds": 7200, "companion_seconds": 1800}


async def test_perfil_respeita_presenca_invisivel_e_ponto_ativo(perfil_client):
    alvo_token, alvo_id = await register_user(perfil_client, "alvo@example.com", "Alvo")
    colega_token, colega_id = await register_user(perfil_client, "c@example.com", "Colega")
    estranho_token, _ = await register_user(perfil_client, "e@example.com", "Estranho")

    async with perfil_client.session_factory() as session:
        board = Board(title="App Social", owner_id=alvo_id)
        session.add(board)
        await session.flush()
        session.add(
            BoardMember(board_id=board.id, user_id=colega_id, role=BoardRole.MEMBER.value)
        )
        session.add(
            TimeEntry(
                user_id=alvo_id,
                board_id=board.id,
                started_at=datetime.now(UTC) - timedelta(minutes=15),
                ended_at=None,
                duration_seconds=0,
            )
        )
        await session.commit()

    # Online com Ponto aberto: colega vê presença ativa; estranho vê offline
    resp_col = await perfil_client.get(
        f"/api/v1/usuarios/{alvo_id}/perfil", headers=auth(colega_token)
    )
    assert resp_col.json()["presenca"]["ativo"] is True
    assert resp_col.json()["presenca"]["estado"] == "online"
    assert resp_col.json()["presenca"]["atividade"] == "trabalhando no Ponto"

    resp_est = await perfil_client.get(
        f"/api/v1/usuarios/{alvo_id}/perfil", headers=auth(estranho_token)
    )
    assert resp_est.json()["presenca"]["ativo"] is False
    assert resp_est.json()["presenca"]["estado"] == "offline"

    # Invisível: até colega vê offline e sem atividade
    patch = await perfil_client.patch(
        "/api/v1/usuarios/me/presenca",
        json={"estado": "invisivel"},
        headers=auth(alvo_token),
    )
    assert patch.status_code == 200

    resp_hidden = await perfil_client.get(
        f"/api/v1/usuarios/{alvo_id}/perfil", headers=auth(colega_token)
    )
    assert resp_hidden.json()["presenca"] == {
        "estado": "offline",
        "atividade": None,
        "projeto_id": None,
        "ativo": False,
    }


async def seed_equipped_cosmetics(client: AsyncClient, user_id: uuid.UUID) -> None:
    selected = {
        "neon-violeta",
        "constelacao-dourada",
        "halo-lendario",
        "mentor",
    }
    async with client.session_factory() as session:
        for item in SEED_COSMETICOS:
            if item["slug"] not in selected:
                continue
            cosmetico = Cosmetico(
                slug=str(item["slug"]),
                nome=str(item["nome"]),
                descricao=str(item["descricao"]),
                categoria=str(item["categoria"]),
                raridade=str(item["raridade"]),
                preco_creditos=int(item["preco_creditos"]),
                token_key=str(item["token_key"]),
            )
            session.add(cosmetico)
            await session.flush()
            session.add(
                UsuarioEquipamento(
                    user_id=user_id,
                    categoria=str(item["categoria"]),
                    cosmetico_id=cosmetico.id,
                )
            )
        await session.commit()


async def seed_badges(
    client: AsyncClient,
    user_id: uuid.UUID,
    *,
    total: int = 5,
    pinned: int = 4,
) -> None:
    raridades = ["comum", "rara", "epica", "lendaria"]
    async with client.session_factory() as session:
        for index in range(total):
            badge = Badge(
                name=f"Badge {index + 1}",
                description=f"Conquista {index + 1}",
                icon="award",
                grant_type=BadgeGrantType.MERIT.value,
                raridade=raridades[index % len(raridades)],
                credit_reward=50,
            )
            session.add(badge)
            await session.flush()
            session.add(
                UserBadge(
                    user_id=user_id,
                    badge_id=badge.id,
                    is_pinned=index < pinned,
                    justification="Destaque",
                )
            )
        await session.commit()


async def test_perfil_inclui_cosmeticos_equipados_e_badges_fixadas(perfil_client):
    target_token, target_id = await register_user(
        perfil_client, "alvo@example.com", "Alvo Perfil"
    )
    viewer_token, _ = await register_user(perfil_client, "viewer@example.com", "Viewer")
    await seed_equipped_cosmetics(perfil_client, target_id)
    await seed_badges(perfil_client, target_id, total=5, pinned=4)

    response = await perfil_client.get(
        f"/api/v1/usuarios/{target_id}/perfil", headers=auth(viewer_token)
    )
    assert response.status_code == 200, response.text
    assert "alvo@example.com" not in response.text
    body = response.json()

    cosmeticos = body["cosmeticos_equipados"]
    assert set(cosmeticos.keys()) == {"moldura", "capa", "efeito", "titulo"}
    assert cosmeticos["moldura"]["token_key"] == "neon-violeta"
    assert cosmeticos["moldura"]["nome"] == "Neon Violeta"
    assert cosmeticos["capa"]["token_key"] == "constelacao-dourada"
    assert cosmeticos["efeito"]["token_key"] == "halo-lendario"
    assert cosmeticos["titulo"]["token_key"] == "mentor"
    assert cosmeticos["titulo"]["categoria"] == "titulo"

    assert len(body["badges"]) == 5
    assert all("is_pinned" in item for item in body["badges"])
    assert sum(1 for item in body["badges"] if item["is_pinned"]) == 4
    assert len(body["badges_destaque"]) == 3
    assert all(item["is_pinned"] is True for item in body["badges_destaque"])
    assert all(item["user"] is None for item in body["badges_destaque"])
    assert body["badges_destaque"][0]["badge"]["raridade"] in {
        "comum",
        "rara",
        "epica",
        "lendaria",
    }
    assert target_token


async def test_hover_card_exige_autenticacao(perfil_client):
    response = await perfil_client.get(f"/api/v1/usuarios/{uuid.uuid4()}/hover-card")
    assert response.status_code == 401


async def test_hover_card_usuario_inexistente_ou_inativo_retorna_404(perfil_client):
    viewer_token, _ = await register_user(perfil_client, "viewer@example.com", "Viewer")
    _, inactive_id = await register_user(perfil_client, "inactive@example.com", "Inativo")

    missing = await perfil_client.get(
        f"/api/v1/usuarios/{uuid.uuid4()}/hover-card", headers=auth(viewer_token)
    )
    assert missing.status_code == 404

    async with perfil_client.session_factory() as session:
        user = await session.get(User, inactive_id)
        user.is_active = False
        await session.commit()

    inactive = await perfil_client.get(
        f"/api/v1/usuarios/{inactive_id}/hover-card", headers=auth(viewer_token)
    )
    assert inactive.status_code == 404


async def test_hover_card_nunca_expoe_email_e_traz_cosmeticos_badges_contadores_e_vinculo(
    perfil_client,
):
    target_token, target_id = await register_user(
        perfil_client, "alvo@example.com", "Alvo Card", PapelConta.GERENTE.value
    )
    viewer_token, viewer_id = await register_user(
        perfil_client, "viewer@example.com", "Viewer Card"
    )
    stranger_token, _ = await register_user(perfil_client, "stranger@example.com", "Stranger")
    await seed_equipped_cosmetics(perfil_client, target_id)
    await seed_badges(perfil_client, target_id, total=6, pinned=5)

    async with perfil_client.session_factory() as session:
        target = await session.get(User, target_id)
        target.presenca = "focado"
        target.presenca_atividade = "Revisando PR"
        target.presenca_visto_em = datetime.now(UTC)
        await session.commit()

    follow = await perfil_client.post(
        f"/api/v1/usuarios/{target_id}/seguir", headers=auth(viewer_token)
    )
    assert follow.status_code == 200, follow.text
    follow_back = await perfil_client.post(
        f"/api/v1/usuarios/{viewer_id}/seguir", headers=auth(target_token)
    )
    assert follow_back.status_code == 200, follow_back.text

    response = await perfil_client.get(
        f"/api/v1/usuarios/{target_id}/hover-card", headers=auth(viewer_token)
    )
    assert response.status_code == 200, response.text
    assert "alvo@example.com" not in response.text
    body = response.json()
    assert "email" not in body

    assert body["id"] == str(target_id)
    assert body["nome"] == "Alvo Card"
    assert body["papel_conta"] == "gerente"
    assert body["presenca"] == {
        "estado": "focado",
        "atividade": "Revisando PR",
        "projeto_id": None,
        "ativo": True,
    }
    assert set(body["cosmeticos_equipados"].keys()) == {"moldura", "capa", "efeito", "titulo"}
    assert body["cosmeticos_equipados"]["moldura"]["token_key"] == "neon-violeta"
    assert body["cosmeticos_equipados"]["capa"]["token_key"] == "constelacao-dourada"
    assert body["cosmeticos_equipados"]["efeito"]["token_key"] == "halo-lendario"
    assert body["cosmeticos_equipados"]["titulo"]["nome"] == "Mentor"

    assert body["total_badges"] == 6
    assert len(body["badges_destaque"]) == 3
    assert all(item["is_pinned"] is True for item in body["badges_destaque"])
    assert all(item["user"] is None for item in body["badges_destaque"])
    assert body["contadores"] == {"seguindo": 1, "seguidores": 1}
    assert body["vinculo"] == {"seguindo": True, "me_segue": True, "colegas": False}

    # Estranho não vê presença ativa nem atividade (regra de vínculo)
    stranger_resp = await perfil_client.get(
        f"/api/v1/usuarios/{target_id}/hover-card", headers=auth(stranger_token)
    )
    assert stranger_resp.status_code == 200
    stranger_body = stranger_resp.json()
    assert "alvo@example.com" not in stranger_resp.text
    assert stranger_body["presenca"] == {
        "estado": "offline",
        "atividade": None,
        "projeto_id": None,
        "ativo": False,
    }
    assert stranger_body["vinculo"] == {"seguindo": False, "me_segue": False, "colegas": False}


async def test_hover_card_respeita_modo_invisivel(perfil_client):
    target_token, target_id = await register_user(
        perfil_client, "alvo@example.com", "Alvo Invisível"
    )
    viewer_token, _ = await register_user(perfil_client, "viewer@example.com", "Viewer")
    follow = await perfil_client.post(
        f"/api/v1/usuarios/{target_id}/seguir", headers=auth(viewer_token)
    )
    assert follow.status_code == 200

    async with perfil_client.session_factory() as session:
        target = await session.get(User, target_id)
        target.presenca = "invisivel"
        target.presenca_atividade = "Trabalho secreto"
        target.presenca_visto_em = datetime.now(UTC)
        await session.commit()

    response = await perfil_client.get(
        f"/api/v1/usuarios/{target_id}/hover-card", headers=auth(viewer_token)
    )
    assert response.status_code == 200, response.text
    assert "Trabalho secreto" not in response.text
    assert response.json()["presenca"] == {
        "estado": "offline",
        "atividade": None,
        "projeto_id": None,
        "ativo": False,
    }
    assert target_token
