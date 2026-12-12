import base64
import json
import uuid
from datetime import UTC, datetime

import pytest

from backend.error import UnprocessableEntityError
from backend.pagination import decode_cursor, encode_cursor

IDENTIFICADOR = uuid.UUID("11111111-1111-1111-1111-111111111111")


def test_cursor_faz_ida_e_volta_em_utc() -> None:
    instante = datetime(2026, 12, 12, 15, 30, tzinfo=UTC)

    instante_lido, id_lido = decode_cursor(encode_cursor(instante, IDENTIFICADOR))

    assert instante_lido == instante
    assert instante_lido.tzinfo is not None
    assert id_lido == IDENTIFICADOR


def test_cursor_trata_instante_sem_fuso_como_utc() -> None:
    instante = datetime(2026, 12, 12, 15, 30)

    instante_lido, _ = decode_cursor(encode_cursor(instante, IDENTIFICADOR))

    assert instante_lido == instante.replace(tzinfo=UTC)


def test_cursor_legado_do_companion_continua_legivel() -> None:
    payload = json.dumps(
        {"e": "2026-12-12T15:30:00+00:00", "i": str(IDENTIFICADOR)}, separators=(",", ":")
    )
    legado = base64.urlsafe_b64encode(payload.encode()).decode()

    instante_lido, id_lido = decode_cursor(legado)

    assert instante_lido == datetime(2026, 12, 12, 15, 30, tzinfo=UTC)
    assert id_lido == IDENTIFICADOR


@pytest.mark.parametrize("invalido", ["sem-base64", base64.urlsafe_b64encode(b"{}").decode()])
def test_cursor_invalido_devolve_erro_de_validacao(invalido: str) -> None:
    with pytest.raises(UnprocessableEntityError):
        decode_cursor(invalido)
