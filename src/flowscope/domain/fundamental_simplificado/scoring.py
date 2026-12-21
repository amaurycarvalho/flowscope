"""Funções puras de pontuação do perfil simplificado."""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from decimal import Decimal

_ZERO = Decimal(0)
_CEM = Decimal(100)
_VINTE_DOIS_E_MEIO = Decimal("22.5")


def truncar_escore(escore: Decimal) -> Decimal:
    """Limita o escore ao intervalo fechado de 0 a 100."""
    return max(_ZERO, min(_CEM, escore))


def interpolar_linear(
    valor: Decimal, x0: Decimal, y0: Decimal, x1: Decimal, y1: Decimal
) -> Decimal:
    """Interpola linearmente sem arredondamento intermediário."""
    if x1 == x0:
        return y0
    return y0 + (valor - x0) * (y1 - y0) / (x1 - x0)


def mapear_curva(
    valor: Decimal,
    pontos: Sequence[tuple[Decimal, Decimal]],
) -> Decimal:
    """Mapeia um valor por pontos de corte, com clamp nos extremos."""
    ordenados = tuple(sorted(pontos, key=lambda item: item[0]))
    if valor <= ordenados[0][0]:
        return truncar_escore(ordenados[0][1])
    if valor >= ordenados[-1][0]:
        return truncar_escore(ordenados[-1][1])
    for (x0, y0), (x1, y1) in itertools.pairwise(ordenados):
        if x0 <= valor <= x1:
            return truncar_escore(interpolar_linear(valor, x0, y0, x1, y1))
    return truncar_escore(ordenados[-1][1])


def calcular_graham_number(
    lpa: Decimal | None, vpa: Decimal | None
) -> Decimal | None:
    """Calcula ``sqrt(22,5 × LPA × VPA)`` quando ambos são positivos."""
    if lpa is None or vpa is None or lpa <= _ZERO or vpa <= _ZERO:
        return None
    return (_VINTE_DOIS_E_MEIO * lpa * vpa).sqrt()


def calcular_margem(
    valor_referencia: Decimal | None, preco: Decimal | None
) -> Decimal | None:
    """Calcula ``(valor_referencia - preco) / valor_referencia``."""
    if (
        valor_referencia is None
        or preco is None
        or valor_referencia <= _ZERO
    ):
        return None
    return (valor_referencia - preco) / valor_referencia


__all__ = [
    "calcular_graham_number",
    "calcular_margem",
    "interpolar_linear",
    "mapear_curva",
    "truncar_escore",
]
