"""Testes de rota da Contratação (#177): Vaga, Constraint e Candidatura."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import BoardMember
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaValida12345"


@pytest_asyncio.fixture
async def contratacao_client():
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


async def register_and_login(
    client: AsyncClient, email: str, papel_conta: str = "desenvolvedor"
) -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "nome": email.split("@")[0],
            "papel_conta": papel_conta,
        },
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return {"token": login.json()["access_token"], "user": response.json()}


async def create_projeto(client: AsyncClient, token: str, **extra) -> dict:
    payload = {"title": "Projeto em Contratação", **extra}
    response = await client.post("/api/v1/boards", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def criar_vaga(client: AsyncClient, token: str, board_id: str, **extra) -> dict:
    payload = {
        "titulo": "Desenvolvedor Backend",
        "quantidade_pessoas": 2,
        "pagamento_por_hora": 50,
        "desafio": "Construir uma API",
        "prazo_dias": 30,
        "constraint": {
            "tipo": "dedicacao_exclusiva_horas_dia",
            "horas_por_dia": 4,
        },
        **extra,
    }
    response = await client.post(
        f"/api/v1/contratacao/boards/{board_id}/vagas", json=payload, headers=auth(token)
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest_asyncio.fixture
async def cenario(contratacao_client: AsyncClient):
    """Gerente com um Projeto em Contratação e um Desenvolvedor."""
    gerente = await register_and_login(contratacao_client, "gerente@uni.org", "gerente")
    dev = await register_and_login(contratacao_client, "dev@uni.org")
    outro = await register_and_login(contratacao_client, "outro@uni.org")
    projeto = await create_projeto(
        contratacao_client,
        gerente["token"],
        desafio="Desafio do projeto",
        prazo_dias=30,
    )
    return {
        "gerente": gerente,
        "dev": dev,
        "outro": outro,
        "projeto": projeto,
        "board_id": projeto["id"],
    }


# --- Projeto: Estado do Projeto, desafio e prazo ---


@pytest.mark.asyncio
async def test_projeto_nasce_em_contratacao_com_desafio_e_prazo(
    contratacao_client: AsyncClient, cenario
):
    projeto = cenario["projeto"]
    assert projeto["estado"] == "contratando"
    assert projeto["desafio"] == "Desafio do projeto"
    assert projeto["prazo_dias"] == 30


@pytest.mark.asyncio
async def test_gerente_muda_estado_do_projeto(contratacao_client: AsyncClient, cenario):
    board_id = cenario["board_id"]
    response = await contratacao_client.patch(
        f"/api/v1/boards/{board_id}",
        json={"estado": "em_andamento"},
        headers=auth(cenario["gerente"]["token"]),
    )
    assert response.status_code == 200, response.text
    assert response.json()["estado"] == "em_andamento"

    invalido = await contratacao_client.patch(
        f"/api/v1/boards/{board_id}",
        json={"estado": "pausado"},
        headers=auth(cenario["gerente"]["token"]),
    )
    assert invalido.status_code == 422


# --- Vitrine ---


@pytest.mark.asyncio
async def test_vitrine_e_acessivel_a_autenticados_e_mostra_constraints(
    contratacao_client: AsyncClient, cenario
):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])

    response = await contratacao_client.get("/api/v1/vagas", headers=auth(cenario["dev"]["token"]))
    assert response.status_code == 200, response.text
    vagas = response.json()
    assert len(vagas) == 1
    item = vagas[0]
    assert item["id"] == vaga["id"]
    assert item["pagamento_por_hora"] == 50
    assert item["desafio"] == "Construir uma API"
    assert item["prazo_dias"] == 30
    assert item["constraint"]["tipo"] == "dedicacao_exclusiva_horas_dia"
    assert item["constraint"]["horas_por_dia"] == 4
    assert item["constraint"]["rotulo"] == "Dedicação exclusiva de 4 h/dia"
    assert item["board"]["title"] == "Projeto em Contratação"
    assert item["board"]["estado"] == "contratando"

    anonimo = await contratacao_client.get("/api/v1/vagas")
    assert anonimo.status_code == 401


@pytest.mark.asyncio
async def test_vitrine_exclui_projeto_em_andamento(contratacao_client: AsyncClient, cenario):
    await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    await contratacao_client.patch(
        f"/api/v1/boards/{cenario['board_id']}",
        json={"estado": "em_andamento"},
        headers=auth(cenario["gerente"]["token"]),
    )
    response = await contratacao_client.get("/api/v1/vagas", headers=auth(cenario["dev"]["token"]))
    assert response.status_code == 200
    assert response.json() == []


# --- Vagas: permissões ---


@pytest.mark.asyncio
async def test_gerente_publica_edita_e_remove_vagas(contratacao_client: AsyncClient, cenario):
    gerente = auth(cenario["gerente"]["token"])
    board_id = cenario["board_id"]

    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], board_id)
    assert vaga["titulo"] == "Desenvolvedor Backend"

    listagem = await contratacao_client.get(
        f"/api/v1/contratacao/boards/{board_id}/vagas", headers=gerente
    )
    assert listagem.status_code == 200
    assert len(listagem.json()) == 1

    atualizada = await contratacao_client.patch(
        f"/api/v1/contratacao/vagas/{vaga['id']}",
        json={"pagamento_por_hora": 80, "titulo": "Dev Pleno"},
        headers=gerente,
    )
    assert atualizada.status_code == 200, atualizada.text
    assert atualizada.json()["pagamento_por_hora"] == 80
    assert atualizada.json()["titulo"] == "Dev Pleno"

    removida = await contratacao_client.delete(
        f"/api/v1/contratacao/vagas/{vaga['id']}", headers=gerente
    )
    assert removida.status_code == 204
    listagem = await contratacao_client.get(
        f"/api/v1/contratacao/boards/{board_id}/vagas", headers=gerente
    )
    assert listagem.json() == []


@pytest.mark.asyncio
async def test_desenvolvedor_nao_gerencia_vagas(contratacao_client: AsyncClient, cenario):
    dev = auth(cenario["dev"]["token"])
    board_id = cenario["board_id"]

    criar = await contratacao_client.post(
        f"/api/v1/contratacao/boards/{board_id}/vagas",
        json={"titulo": "Vaga"},
        headers=dev,
    )
    assert criar.status_code == 403

    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], board_id)
    editar = await contratacao_client.patch(
        f"/api/v1/contratacao/vagas/{vaga['id']}",
        json={"titulo": "Hackeada"},
        headers=dev,
    )
    assert editar.status_code == 403

    remover = await contratacao_client.delete(
        f"/api/v1/contratacao/vagas/{vaga['id']}", headers=dev
    )
    assert remover.status_code == 403

    outsider = auth(cenario["outro"]["token"])
    criar_outsider = await contratacao_client.post(
        f"/api/v1/contratacao/boards/{board_id}/vagas",
        json={"titulo": "Vaga"},
        headers=outsider,
    )
    assert criar_outsider.status_code == 403


@pytest.mark.asyncio
async def test_gerente_publica_edita_e_remove_constraint(contratacao_client: AsyncClient, cenario):
    gerente = auth(cenario["gerente"]["token"])
    board_id = cenario["board_id"]
    vaga = await criar_vaga(
        contratacao_client,
        cenario["gerente"]["token"],
        board_id,
        constraint=None,
    )
    assert vaga["constraint"] is None

    criada = await contratacao_client.post(
        f"/api/v1/contratacao/vagas/{vaga['id']}/constraint",
        json={
            "tipo": "horario_fixo",
            "horario_inicio": "08:00",
            "horario_fim": "12:00",
            "dias_semana": "seg, qua, sex",
        },
        headers=gerente,
    )
    assert criada.status_code == 201, criada.text
    constraint = criada.json()
    assert constraint["tipo"] == "horario_fixo"
    assert constraint["rotulo"] == "Horário fixo 08:00–12:00 nos dias seg, qua, sex"

    editada = await contratacao_client.patch(
        f"/api/v1/contratacao/constraints/{constraint['id']}",
        json={"horario_fim": "14:00"},
        headers=gerente,
    )
    assert editada.status_code == 200, editada.text
    assert editada.json()["horario_fim"] == "14:00"

    # Constraint única por Vaga: não aceita uma segunda.
    duplicada = await contratacao_client.post(
        f"/api/v1/contratacao/vagas/{vaga['id']}/constraint",
        json={"tipo": "outra", "descricao": "Outra"},
        headers=gerente,
    )
    assert duplicada.status_code == 409

    # Desenvolvedor não gerencia a Constraint.
    dev = auth(cenario["dev"]["token"])
    proibida = await contratacao_client.patch(
        f"/api/v1/contratacao/constraints/{constraint['id']}",
        json={"horas_por_dia": 8},
        headers=dev,
    )
    assert proibida.status_code == 403

    removida = await contratacao_client.delete(
        f"/api/v1/contratacao/constraints/{constraint['id']}", headers=gerente
    )
    assert removida.status_code == 204

    recriada = await contratacao_client.post(
        f"/api/v1/contratacao/vagas/{vaga['id']}/constraint",
        json={"tipo": "outra", "descricao": "Outra"},
        headers=gerente,
    )
    assert recriada.status_code == 201


@pytest.mark.asyncio
async def test_constraint_aceita_formas_estruturadas(contratacao_client: AsyncClient, cenario):
    gerente = auth(cenario["gerente"]["token"])
    vaga = await criar_vaga(
        contratacao_client, cenario["gerente"]["token"], cenario["board_id"], constraint=None
    )
    response = await contratacao_client.post(
        f"/api/v1/contratacao/vagas/{vaga['id']}/constraint",
        json={
            "tipo": "horario_fixo",
            "horario_inicio": "8",
            "horario_fim": "12",
            "dias_semana": "Segunda, quarta",
        },
        headers=gerente,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["horario_inicio"] == "08:00"
    assert body["dias_semana"] == "segunda, quarta"

    invalida = await contratacao_client.post(
        f"/api/v1/contratacao/vagas/{vaga['id']}/constraint",
        json={"tipo": "horario_fixo", "horario_inicio": "12:00", "horario_fim": "08:00"},
        headers=gerente,
    )
    assert invalida.status_code == 422


# --- Candidaturas ---


@pytest.mark.asyncio
async def test_desenvolvedor_cria_e_retira_candidatura(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    dev = auth(cenario["dev"]["token"])

    criada = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas",
        json={"mensagem": "Quero ajudar"},
        headers=dev,
    )
    assert criada.status_code == 201, criada.text
    candidatura = criada.json()
    assert candidatura["status"] == "pendente"
    assert candidatura["candidato_id"] == cenario["dev"]["user"]["id"]
    assert candidatura["candidato"]["email"] == "dev@uni.org"

    minhas = await contratacao_client.get("/api/v1/candidaturas", headers=dev)
    assert minhas.status_code == 200
    assert [c["id"] for c in minhas.json()] == [candidatura["id"]]

    retirada = await contratacao_client.delete(
        f"/api/v1/candidaturas/{candidatura['id']}", headers=dev
    )
    assert retirada.status_code == 204
    minhas = await contratacao_client.get("/api/v1/candidaturas", headers=dev)
    assert minhas.json() == []


@pytest.mark.asyncio
async def test_uma_candidatura_por_pessoa_por_vaga(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    dev = auth(cenario["dev"]["token"])
    primeira = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=dev
    )
    assert primeira.status_code == 201

    duplicada = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=dev
    )
    assert duplicada.status_code == 409


@pytest.mark.asyncio
async def test_gerente_cria_vaga_nao_se_candidata_e_outro_pode(
    contratacao_client: AsyncClient, cenario
):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    gerente = auth(cenario["gerente"]["token"])
    dev = auth(cenario["dev"]["token"])
    outro = auth(cenario["outro"]["token"])

    negado = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=gerente
    )
    assert negado.status_code == 403

    aceito = await contratacao_client.post(f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=dev)
    assert aceito.status_code == 201
    tambem = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=outro
    )
    assert tambem.status_code == 201

    # Dev não pode retirar a candidatura de outra pessoa.
    retirada = await contratacao_client.delete(
        f"/api/v1/candidaturas/{aceito.json()['id']}", headers=outro
    )
    assert retirada.status_code == 403


@pytest.mark.asyncio
async def test_candidatura_so_em_projeto_em_contratacao(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    await contratacao_client.patch(
        f"/api/v1/boards/{cenario['board_id']}",
        json={"estado": "concluido"},
        headers=auth(cenario["gerente"]["token"]),
    )
    response = await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas",
        headers=auth(cenario["dev"]["token"]),
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_gerente_lista_candidatos_e_seleciona_um(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    dev = auth(cenario["dev"]["token"])
    gerente = auth(cenario["gerente"]["token"])

    candidatura = (
        await contratacao_client.post(
            f"/api/v1/vagas/{vaga['id']}/candidaturas", json={"mensagem": "Quero"}, headers=dev
        )
    ).json()
    await contratacao_client.post(
        f"/api/v1/vagas/{vaga['id']}/candidaturas",
        headers=auth(cenario["outro"]["token"]),
    )

    candidatos = await contratacao_client.get(
        f"/api/v1/contratacao/boards/{cenario['board_id']}/candidatos", headers=gerente
    )
    assert candidatos.status_code == 200, candidatos.text
    nomes = {c["candidato"]["email"] for c in candidatos.json()}
    assert nomes == {"dev@uni.org", "outro@uni.org"}
    assert all(c["vaga_titulo"] == "Desenvolvedor Backend" for c in candidatos.json())
    assert all(c["status"] == "pendente" for c in candidatos.json())

    por_board = await contratacao_client.get(
        f"/api/v1/contratacao/boards/{cenario['board_id']}/candidaturas", headers=gerente
    )
    assert por_board.status_code == 200
    assert len(por_board.json()) == 2

    por_vaga = await contratacao_client.get(
        f"/api/v1/contratacao/vagas/{vaga['id']}/candidaturas", headers=gerente
    )
    assert por_vaga.status_code == 200
    assert len(por_vaga.json()) == 2

    selecionada = await contratacao_client.post(
        f"/api/v1/contratacao/candidaturas/{candidatura['id']}/selecionar",
        headers=gerente,
    )
    assert selecionada.status_code == 200, selecionada.text
    body = selecionada.json()
    assert body["status"] == "selecionada"
    assert body["selecionada_em"] is not None
    assert body["selecionada_por_id"] == cenario["gerente"]["user"]["id"]

    # A seleção vincula o candidato ao Projeto como member.
    members = await contratacao_client.get(
        f"/api/v1/boards/{cenario['board_id']}/members", headers=gerente
    )
    assert members.status_code == 200
    papeis = {m["user_id"]: m["role"] for m in members.json()}
    assert papeis[cenario["dev"]["user"]["id"]] == "member"

    async with contratacao_client.session_factory() as session:
        member = await session.scalar(
            select(BoardMember).where(
                BoardMember.board_id == cenario["board_id"],
                BoardMember.user_id == cenario["dev"]["user"]["id"],
            )
        )
        assert member is not None
        assert member.role == "member"


@pytest.mark.asyncio
async def test_selecionar_candidatura_so_em_projeto_em_contratacao(
    contratacao_client: AsyncClient, cenario
):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    candidatura = (
        await contratacao_client.post(
            f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=auth(cenario["dev"]["token"])
        )
    ).json()
    gerente = auth(cenario["gerente"]["token"])
    await contratacao_client.patch(
        f"/api/v1/boards/{cenario['board_id']}",
        json={"estado": "em_andamento"},
        headers=gerente,
    )

    response = await contratacao_client.post(
        f"/api/v1/contratacao/candidaturas/{candidatura['id']}/selecionar", headers=gerente
    )
    assert response.status_code == 400
    assert "Contratação" in response.json()["error"]

    # O candidato não vira Membro do Projeto fora da Contratação.
    members = await contratacao_client.get(
        f"/api/v1/boards/{cenario['board_id']}/members", headers=gerente
    )
    assert all(m["user_id"] != cenario["dev"]["user"]["id"] for m in members.json())


@pytest.mark.asyncio
async def test_editar_vaga_so_em_projeto_em_contratacao(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    gerente = auth(cenario["gerente"]["token"])
    await contratacao_client.patch(
        f"/api/v1/boards/{cenario['board_id']}",
        json={"estado": "em_andamento"},
        headers=gerente,
    )

    response = await contratacao_client.patch(
        f"/api/v1/contratacao/vagas/{vaga['id']}",
        json={"pagamento_por_hora": 80},
        headers=gerente,
    )
    assert response.status_code == 400
    assert "Contratação" in response.json()["error"]


@pytest.mark.asyncio
async def test_selecionar_e_rejeitar_exigem_gerente(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    candidatura = (
        await contratacao_client.post(
            f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=auth(cenario["dev"]["token"])
        )
    ).json()
    dev = auth(cenario["dev"]["token"])

    for acao in ("selecionar", "rejeitar"):
        response = await contratacao_client.post(
            f"/api/v1/contratacao/candidaturas/{candidatura['id']}/{acao}", headers=dev
        )
        assert response.status_code == 403

    rejeitada = await contratacao_client.post(
        f"/api/v1/contratacao/candidaturas/{candidatura['id']}/rejeitar",
        headers=auth(cenario["gerente"]["token"]),
    )
    assert rejeitada.status_code == 200
    assert rejeitada.json()["status"] == "rejeitada"


@pytest.mark.asyncio
async def test_leituras_de_candidaturas_somente_do_proprio_escopo(
    contratacao_client: AsyncClient, cenario
):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    dev = auth(cenario["dev"]["token"])
    outro = auth(cenario["outro"]["token"])
    gerente = auth(cenario["gerente"]["token"])

    await contratacao_client.post(f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=dev)
    await contratacao_client.post(f"/api/v1/vagas/{vaga['id']}/candidaturas", headers=outro)

    # Um outsider não lê candidaturas do Projeto.
    outsider = await register_and_login(contratacao_client, "fora@uni.org")
    fora = await contratacao_client.get(
        f"/api/v1/contratacao/boards/{cenario['board_id']}/candidaturas",
        headers=auth(outsider["token"]),
    )
    assert fora.status_code == 403

    fora_vaga = await contratacao_client.get(
        f"/api/v1/contratacao/vagas/{vaga['id']}/candidaturas",
        headers=auth(outsider["token"]),
    )
    assert fora_vaga.status_code == 403

    # Um membro (member) lê apenas as próprias Candidaturas ao listar a Vaga.
    await contratacao_client.post(
        f"/api/v1/boards/{cenario['board_id']}/members",
        json={"user_id": cenario["outro"]["user"]["id"], "role": "member"},
        headers=gerente,
    )
    do_member = await contratacao_client.get(
        f"/api/v1/contratacao/vagas/{vaga['id']}/candidaturas", headers=outro
    )
    assert do_member.status_code == 200
    assert {c["candidato_id"] for c in do_member.json()} == {cenario["outro"]["user"]["id"]}

    # O Gerente (owner) vê todas.
    todas = await contratacao_client.get(
        f"/api/v1/contratacao/vagas/{vaga['id']}/candidaturas", headers=gerente
    )
    assert len(todas.json()) == 2


@pytest.mark.asyncio
async def test_viewer_nao_le_candidaturas_do_projeto(contratacao_client: AsyncClient, cenario):
    await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    await contratacao_client.post(
        f"/api/v1/boards/{cenario['board_id']}/members",
        json={"user_id": cenario["outro"]["user"]["id"], "role": "viewer"},
        headers=auth(cenario["gerente"]["token"]),
    )
    viewer = auth(cenario["outro"]["token"])
    for path in (
        f"/api/v1/contratacao/boards/{cenario['board_id']}/candidaturas",
        f"/api/v1/contratacao/boards/{cenario['board_id']}/candidatos",
    ):
        response = await contratacao_client.get(path, headers=viewer)
        assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_admin_gerencia_vagas(contratacao_client: AsyncClient, cenario):
    vaga = await criar_vaga(contratacao_client, cenario["gerente"]["token"], cenario["board_id"])
    await contratacao_client.post(
        f"/api/v1/boards/{cenario['board_id']}/members",
        json={"user_id": cenario["outro"]["user"]["id"], "role": "admin"},
        headers=auth(cenario["gerente"]["token"]),
    )
    admin = auth(cenario["outro"]["token"])
    response = await contratacao_client.patch(
        f"/api/v1/contratacao/vagas/{vaga['id']}",
        json={"pagamento_por_hora": 99},
        headers=admin,
    )
    assert response.status_code == 200, response.text
    assert response.json()["pagamento_por_hora"] == 99


@pytest.mark.asyncio
async def test_valida_vaga_payload(contratacao_client: AsyncClient, cenario):
    response = await contratacao_client.post(
        f"/api/v1/contratacao/boards/{cenario['board_id']}/vagas",
        json={"titulo": "Vaga", "pagamento_por_hora": -10},
        headers=auth(cenario["gerente"]["token"]),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_rotas_de_contratacao_exigem_autenticacao(contratacao_client: AsyncClient):
    vaga_id = "00000000-0000-0000-0000-000000000000"
    for method, path in (
        ("get", "/api/v1/vagas"),
        ("post", f"/api/v1/vagas/{vaga_id}/candidaturas"),
        ("get", "/api/v1/candidaturas"),
    ):
        response = await getattr(contratacao_client, method)(path)
        assert response.status_code == 401, (method, path, response.status_code)
