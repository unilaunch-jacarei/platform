from datetime import timedelta
from enum import StrEnum


class EstadoPresenca(StrEnum):
    """Estado escolhido pela própria pessoa para a sua Presença."""

    ONLINE = "online"
    FOCADO = "focado"
    INVISIVEL = "invisivel"


PRESENCA_PADRAO = EstadoPresenca.ONLINE
PRESENCA_TTL = timedelta(minutes=5)
