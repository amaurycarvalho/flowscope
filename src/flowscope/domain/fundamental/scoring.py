"""Funções puras de mapeamento de escores e fórmulas clássicas."""

import itertools
from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models import EstadoCriterio

_CEM = Decimal(100)
_ZERO = Decimal(0)
_VINTE_DOIS_E_MEIO = Decimal("22.5")


def truncar_escore(escore: Decimal) -> Decimal:
    """Trunca um escore para o intervalo fechado de 0 a 100."""
    if escore < _ZERO:
        return _ZERO
    if escore > _CEM:
        return _CEM
    return escore


def interpolar_linear(
    valor: Decimal, x0: Decimal, y0: Decimal, x1: Decimal, y1: Decimal
) -> Decimal:
    """Interpola linearmente ``valor`` entre dois pontos, sem arredondar."""
    if x1 == x0:
        return y0
    fracao = (valor - x0) / (x1 - x0)
    return y0 + fracao * (y1 - y0)


def mapear_escore(
    valor: Decimal | None,
    pontos: Sequence[tuple[Decimal, Decimal]],
    *,
    direcao: str = "maior_melhor",
    reprovado: bool = False,
) -> Decimal | None:
    """Mapeia um valor por pontos de corte com interpolação linear.

    ``pontos`` são pares ``(valor_de_entrada, escore)``; fora dos extremos o
    valor do ponto extremo é usado. ``reprovado=True`` devolve zero mesmo sem
    valor. ``direcao="menor_melhor"`` inverte o escore mapeado.
    """
    if reprovado:
        return _ZERO
    if valor is None:
        return None
    if not pontos:
        return None
    ordenados = sorted(pontos, key=lambda item: item[0])
    if valor <= ordenados[0][0]:
        escore = ordenados[0][1]
    elif valor >= ordenados[-1][0]:
        escore = ordenados[-1][1]
    else:
        escore = _interpolar_entre(valor, ordenados)
    if direcao == "menor_melhor":
        escore = _CEM - escore
    return truncar_escore(escore)


def _interpolar_entre(
    valor: Decimal, ordenados: Sequence[tuple[Decimal, Decimal]]
) -> Decimal:
    """Encontra o segmento adjacente e interpola o escore."""
    for (x0, y0), (x1, y1) in itertools.pairwise(ordenados):
        if x0 <= valor <= x1:
            return interpolar_linear(valor, x0, y0, x1, y1)
    return ordenados[-1][1]


def resultado_reprovado(
    *, motivo: str = "", formula: str = "", fonte: str = ""
) -> tuple[EstadoCriterio, Decimal]:
    """Retorna estado e escore padronizados de um critério reprovado."""
    del motivo, formula, fonte
    return EstadoCriterio.REPROVADO, _ZERO


def calcular_graham_number(
    lpa: Decimal | None, vpa: Decimal | None
) -> Decimal | None:
    """Calcula ``sqrt(22,5 × LPA × VPA)``, ou ``None`` se inviável."""
    if lpa is None or vpa is None or lpa <= _ZERO or vpa <= _ZERO:
        return None
    return (_VINTE_DOIS_E_MEIO * lpa * vpa).sqrt()


def calcular_margem_seguranca(
    valor_intrinseco: Decimal | None, preco: Decimal | None
) -> Decimal | None:
    """Calcula ``(valor_intrinseco - preco) / valor_intrinseco``."""
    if valor_intrinseco is None or preco is None or valor_intrinseco <= _ZERO:
        return None
    return (valor_intrinseco - preco) / valor_intrinseco


def media_disponiveis(valores: Sequence[Decimal | None]) -> Decimal | None:
    """Calcula a média aritmética dos valores presentes, sem arredondar."""
    presentes = [valor for valor in valores if valor is not None]
    if not presentes:
        return None
    return sum(presentes, _ZERO) / Decimal(len(presentes))


def combinacao_linear_escores(
    itens: Sequence[tuple[Decimal | None, Decimal]],
) -> Decimal | None:
    """Combina escores disponíveis ponderados pelos pesos informados."""
    validos = [(escore, peso) for escore, peso in itens if escore is not None and peso > 0]
    if not validos:
        return None
    total_peso = sum((peso for _escore, peso in validos), _ZERO)
    total = sum((escore * peso for escore, peso in validos), _ZERO)
    return truncar_escore(total / total_peso)
