import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, field_validator


class CreditLedgerEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    delta: int
    source_type: str
    source_id: str
    description: str
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class CreditSaldoRead(BaseModel):
    saldo: int


class CreditExtratoRead(BaseModel):
    saldo: int
    items: list[CreditLedgerEntryRead]
