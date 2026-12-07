"""Assinatura e verificação dos certificados de conquistas.

Cada concessão gera uma instância assinada com Ed25519. O payload canônico
amarra a assinatura ao usuário, à badge, ao projeto, ao responsável e à
justificativa, de modo que qualquer alteração invalide o certificado.
"""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from backend.domains.badges.models import Badge, UserBadge

ALGORITHM = "ed25519"
CERTIFICATE_VERSION = 1


def _isoformat(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def canonical_payload(award: UserBadge, badge: Badge) -> bytes:
    """Serializa o certificado de forma determinística para assinatura."""
    payload = {
        "version": CERTIFICATE_VERSION,
        "award_id": str(award.id),
        "user_id": str(award.user_id),
        "badge_id": str(badge.id),
        "board_id": str(badge.board_id) if badge.board_id else None,
        "grant_type": badge.grant_type,
        "awarded_at": _isoformat(award.awarded_at),
        "awarded_by_id": str(award.awarded_by_id) if award.awarded_by_id else None,
        "justification": award.justification,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def payload_as_dict(award: UserBadge, badge: Badge) -> dict[str, Any]:
    return json.loads(canonical_payload(award, badge))


class BadgeSigner:
    """Assina certificados com a chave Ed25519 configurada no servidor."""

    def __init__(self, secret: str) -> None:
        seed = base64.b64decode(secret, validate=True)
        self._private_key = Ed25519PrivateKey.from_private_bytes(seed)
        self._public_raw = self._private_key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw
        )

    @property
    def algorithm(self) -> str:
        return ALGORITHM

    @property
    def key_id(self) -> str:
        return hashlib.sha256(self._public_raw).hexdigest()[:16]

    @property
    def public_key(self) -> str:
        return base64.b64encode(self._public_raw).decode()

    def sign(self, payload: bytes) -> str:
        return base64.b64encode(self._private_key.sign(payload)).decode()

    def verify(self, payload: bytes, signature: str | None) -> bool:
        if not signature:
            return False
        try:
            self._private_key.public_key().verify(
                base64.b64decode(signature, validate=True), payload
            )
        except (InvalidSignature, ValueError, TypeError):
            return False
        return True
