"""Cursor opaco de paginação por (instante, identificador)."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime

from backend.error import UnprocessableEntityError


def _em_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def encode_cursor(value: datetime, item_id: uuid.UUID) -> str:
    """Serializa a posição (instante, id) do último item da página em UTC."""
    payload = json.dumps(
        {"c": _em_utc(value).isoformat(), "i": str(item_id)}, separators=(",", ":")
    )
    return base64.urlsafe_b64encode(payload.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Recupera a posição da página anterior a partir do cursor opaco."""
    try:
        payload = json.loads(base64.b64decode(cursor.encode(), altchars=b"-_", validate=True))
        instante = payload.get("c", payload.get("e"))
        return _em_utc(datetime.fromisoformat(instante)), uuid.UUID(payload["i"])
    except (ValueError, KeyError, TypeError):
        raise UnprocessableEntityError("Cursor de paginação inválido") from None
