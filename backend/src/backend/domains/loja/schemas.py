import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict

CategoriaCosmetico = Literal["moldura", "capa", "efeito", "titulo"]
RaridadeCosmetico = Literal["comum", "rara", "epica", "lendaria"]


class CosmeticoItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    nome: str
    descricao: str
    categoria: CategoriaCosmetico
    raridade: RaridadeCosmetico
    preco_creditos: int
    token_key: str
    owned: bool
    equipped: bool


class LojaCatalogoRead(BaseModel):
    saldo: int
    items: list[CosmeticoItemRead]


class CosmeticoEquipadoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    nome: str
    raridade: RaridadeCosmetico
    token_key: str
    categoria: CategoriaCosmetico


class EquipamentosRead(BaseModel):
    moldura: CosmeticoEquipadoRead | None = None
    capa: CosmeticoEquipadoRead | None = None
    efeito: CosmeticoEquipadoRead | None = None
    titulo: CosmeticoEquipadoRead | None = None


class CompraCosmeticoResponse(BaseModel):
    already_owned: bool
    saldo: int
    item: CosmeticoItemRead


class EquiparCosmeticoRequest(BaseModel):
    cosmetico_id: uuid.UUID | None
