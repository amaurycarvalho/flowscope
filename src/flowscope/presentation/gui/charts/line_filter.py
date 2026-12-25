"""Opções e classificação compartilhadas do filtro de exibição por linha."""

from collections.abc import Sequence
from typing import TypeVar

FILTRO_TODOS = "Todos"
FILTRO_ACIMA = "Acima da linha"
FILTRO_ABAIXO = "Abaixo da linha"
OPCOES_FILTRO = (FILTRO_TODOS, FILTRO_ACIMA, FILTRO_ABAIXO)

MENSAGEM_VAZIO_ACIMA = "Nenhum ticker acima da linha."
MENSAGEM_VAZIO_ABAIXO = "Nenhum ticker abaixo da linha."

T = TypeVar("T")


def normalizar_filtro(filtro: object) -> str:
    """Devolve um filtro válido, usando ``Todos`` para valor ausente ou inválido."""
    return filtro if filtro in OPCOES_FILTRO else FILTRO_TODOS


def passa_filtro(valor: float, filtro: str) -> bool:
    """Indica se um valor numérico deve aparecer no filtro de linha informado."""
    if filtro == FILTRO_ACIMA:
        return valor > 0
    if filtro == FILTRO_ABAIXO:
        return valor < 0
    return True


def mensagem_vazio_filtro(filtro: str) -> str:
    """Devolve a mensagem direcional quando o filtro não deixa tickers."""
    if filtro == FILTRO_ACIMA:
        return MENSAGEM_VAZIO_ACIMA
    if filtro == FILTRO_ABAIXO:
        return MENSAGEM_VAZIO_ABAIXO
    return ""


def filtrar_por_linha(  # noqa: UP047
    itens: Sequence[T],
    valores: Sequence[float],
    filtro: str,
) -> list[tuple[T, float]]:
    """Retorna pares item-valor que atendem ao filtro de linha informado."""
    filtro = normalizar_filtro(filtro)
    return [
        (item, valor)
        for item, valor in zip(itens, valores)
        if passa_filtro(valor, filtro)
    ]
