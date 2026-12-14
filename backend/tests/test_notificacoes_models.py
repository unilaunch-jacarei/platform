from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import configure_mappers

import backend.domains.boards.models  # noqa: F401 — resolve as relações do modelo
import backend.domains.social.models  # noqa: F401 — resolve as relações do modelo
from backend.database import Base
from backend.domains.notificacoes.models import (
    Notificacao,
    NotificacaoEvento,
    NotificacaoTipo,
)


def _check_names(tabela: str) -> set[str]:
    return {
        constraint.name
        for constraint in Base.metadata.tables[tabela].constraints
        if isinstance(constraint, CheckConstraint)
    }


def _foreign_key(coluna: str):
    return next(iter(Base.metadata.tables["notificacoes"].columns[coluna].foreign_keys))


def _indice(nome: str):
    return next(item for item in Base.metadata.tables["notificacoes"].indexes if item.name == nome)


def test_modelo_registra_tabela_e_relacoes() -> None:
    configure_mappers()

    assert "notificacoes" in Base.metadata.tables
    assert Notificacao.recipient.property.mapper.class_.__name__ == "User"
    assert Notificacao.actor.property.mapper.class_.__name__ == "User"
    assert Notificacao.board.property.mapper.class_.__name__ == "Board"
    assert Notificacao.task.property.mapper.class_.__name__ == "Task"
    assert Notificacao.post.property.mapper.class_.__name__ == "Post"


def test_enums_dos_tipos_e_dos_eventos() -> None:
    assert [item.value for item in NotificacaoTipo] == [
        "badge",
        "comment",
        "reply",
        "like",
        "task_assigned",
        "task_completed",
        "task_comment",
        "task_reply",
        "task_mention",
    ]
    assert [item.value for item in NotificacaoEvento] == [
        "post",
        "comment",
        "task",
        "badge_award",
    ]


def test_colunas_do_destinatario_do_evento_e_da_leitura() -> None:
    tabela = Base.metadata.tables["notificacoes"]

    assert tabela.columns["recipient_id"].nullable is False
    assert tabela.columns["type"].nullable is False
    assert isinstance(tabela.columns["type"].type, String)
    assert tabela.columns["count"].nullable is False
    assert tabela.columns["count"].default.arg == 1
    assert str(tabela.columns["count"].server_default.arg) == "1"
    assert tabela.columns["read_at"].nullable is True
    assert tabela.columns["event_type"].nullable is True
    assert tabela.columns["event_id"].nullable is True
    assert tabela.columns["board_id"].nullable is True
    assert tabela.columns["task_id"].nullable is True
    assert tabela.columns["post_id"].nullable is True
    assert tabela.columns["actor_id"].nullable is True


def test_restricoes_de_tipo_contagem_e_consistencia_do_evento() -> None:
    assert {
        "ck_notificacoes_type",
        "ck_notificacoes_count",
        "ck_notificacoes_event_consistency",
    } <= _check_names("notificacoes")


def test_unicidade_por_destinatario_tipo_e_evento() -> None:
    indice = _indice("uq_notificacoes_recipient_type_event")

    assert indice.unique is True
    assert {coluna.name for coluna in indice.columns} == {
        "recipient_id",
        "type",
        "event_type",
        "event_id",
    }
    assert "event_id IS NOT NULL" in str(indice.dialect_options["postgresql"]["where"])
    assert "event_id IS NOT NULL" in str(indice.dialect_options["sqlite"]["where"])


def test_indice_de_nao_lidas_por_destinatario() -> None:
    indice = _indice("ix_notificacoes_recipient_unread")

    assert {coluna.name for coluna in indice.columns} == {"recipient_id"}
    assert "read_at IS NULL" in str(indice.dialect_options["postgresql"]["where"])
    assert "read_at IS NULL" in str(indice.dialect_options["sqlite"]["where"])


def test_exclusoes_preservam_o_historico_e_removem_com_o_destinatario() -> None:
    esperado = {
        "recipient_id": ("usuarios.id", "CASCADE"),
        "actor_id": ("usuarios.id", "SET NULL"),
        "board_id": ("boards.id", "SET NULL"),
        "task_id": ("tasks.id", "SET NULL"),
        "post_id": ("posts.id", "SET NULL"),
    }
    for coluna, (alvo, ondelete) in esperado.items():
        foreign_key = _foreign_key(coluna)
        assert foreign_key.target_fullname == alvo, coluna
        assert foreign_key.ondelete == ondelete, coluna
