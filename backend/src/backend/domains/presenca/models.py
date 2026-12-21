from enum import StrEnum


class EstadoPresenca(StrEnum):
    """Estado escolhido pela própria pessoa para a sua Presença.

    A atividade exibida (Ponto ativo ou rota) é derivada no frontend a partir de
    dados reais; o backend guarda só a preferência de exibição.
    """

    ONLINE = "online"
    FOCADO = "focado"
    INVISIVEL = "invisivel"


PRESENCA_PADRAO = EstadoPresenca.ONLINE
