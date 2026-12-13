import uuid

from backend.domains.boards.mentions import MentionCandidate, find_mentions

ANA = uuid.UUID("11111111-1111-1111-1111-111111111111")
ANA_PAULA = uuid.UUID("22222222-2222-2222-2222-222222222222")
BRUNO = uuid.UUID("33333333-3333-3333-3333-333333333333")
OUTRA_ANA = uuid.UUID("44444444-4444-4444-4444-444444444444")

CANDIDATOS = [
    MentionCandidate(user_id=ANA, name="Ana"),
    MentionCandidate(user_id=ANA_PAULA, name="Ana Paula"),
    MentionCandidate(user_id=BRUNO, name="Bruno (QA)"),
]


def test_encontra_a_mencao_pelo_nome_do_membro() -> None:
    assert find_mentions("Oi @Ana, tudo bem?", CANDIDATOS) == [ANA]


def test_ignora_a_caixa_do_nome_mencionado() -> None:
    assert find_mentions("@ana e @BRUNO (QA)", CANDIDATOS) == [ANA, BRUNO]


def test_nome_mais_longo_vence_o_prefixo_de_outro_membro() -> None:
    assert find_mentions("@Ana Paula revisa", CANDIDATOS) == [ANA_PAULA]


def test_mencao_a_quem_nao_e_do_quadro_nao_vira_vinculo() -> None:
    assert find_mentions("@Carla dá uma olhada", CANDIDATOS) == []


def test_email_e_texto_sem_arroba_nao_geram_mencao() -> None:
    assert find_mentions("escreva para ana@example.com", CANDIDATOS) == []
    assert find_mentions("Ana e Ana Paula revisam", CANDIDATOS) == []


def test_mencao_colada_em_palavra_nao_conta() -> None:
    assert find_mentions("@AnaPaula", CANDIDATOS) == []
    assert find_mentions("@Bruno(QA)", CANDIDATOS) == []


def test_repetir_a_mencao_devolve_o_vinculo_uma_vez() -> None:
    assert find_mentions("@Ana e outra vez @Ana", CANDIDATOS) == [ANA]


def test_nomes_iguais_mencionam_as_duas_pessoas() -> None:
    candidatos = [
        MentionCandidate(user_id=ANA, name="Ana"),
        MentionCandidate(user_id=OUTRA_ANA, name="Ana"),
    ]

    assert find_mentions("@Ana", candidatos) == [ANA, OUTRA_ANA]


def test_texto_sem_candidatos_nao_quebra() -> None:
    assert find_mentions("@Ana", []) == []
    assert find_mentions("", CANDIDATOS) == []
