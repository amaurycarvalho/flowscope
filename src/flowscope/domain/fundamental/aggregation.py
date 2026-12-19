"""Agregação ponderada de critérios, cobertura e classificação de dimensões."""

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models import (
    Dimensao,
    DimensaoResultado,
    EstadoCriterio,
    ParametrosGB,
    ResultadoCriterio,
)

_ZERO = Decimal(0)
_CEM = Decimal(100)


def classificar_dimensao(
    pontuacao: Decimal | None,
    parametros: ParametrosGB,
) -> str | None:
    """Classifica uma pontuação nas faixas versionadas de parâmetros."""
    if pontuacao is None:
        return None
    for rotulo, piso in parametros.faixas:
        if pontuacao >= piso:
            return rotulo
    return parametros.faixas[-1][0]


def calcular_cobertura(
    criterios: Sequence[ResultadoCriterio],
) -> tuple[Decimal, Decimal, Decimal]:
    """Retorna ``(cobertura, peso_aplicavel, peso_avaliado)`` sem arredondar."""
    aplicaveis = [
        criterio
        for criterio in criterios
        if criterio.estado is not EstadoCriterio.NAO_APLICAVEL
    ]
    peso_aplicavel = sum((c.peso for c in aplicaveis), _ZERO)
    peso_avaliado = sum(
        (c.peso for c in aplicaveis if c.avaliado), _ZERO
    )
    if peso_aplicavel <= _ZERO:
        return _ZERO, _ZERO, _ZERO
    return peso_avaliado / peso_aplicavel, peso_aplicavel, peso_avaliado


def criterios_criticos_pendentes(
    criterios: Sequence[ResultadoCriterio],
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios críticos aplicáveis que não foram avaliados."""
    return tuple(
        criterio
        for criterio in criterios
        if criterio.critico
        and criterio.estado is not EstadoCriterio.NAO_APLICAVEL
        and not criterio.avaliado
    )


def pontuacao_ponderada(criterios: Sequence[ResultadoCriterio]) -> Decimal | None:
    """Calcula a média ponderada dos escores avaliados aplicáveis."""
    avaliados = [
        criterio
        for criterio in criterios
        if criterio.avaliado and criterio.estado is not EstadoCriterio.NAO_APLICAVEL
    ]
    peso_total = sum((c.peso for c in avaliados), _ZERO)
    if peso_total <= _ZERO:
        return None
    total = sum(
        ((c.escore if c.escore is not None else _ZERO) * c.peso for c in avaliados),
        _ZERO,
    )
    return total / peso_total


def agregar_dimensao(
    dimensao: Dimensao,
    criterios: Sequence[ResultadoCriterio],
    parametros: ParametrosGB,
) -> DimensaoResultado:
    """Agrega critérios em uma dimensão, aplicando críticos e cobertura."""
    lista = tuple(criterios)
    cobertura, _aplicavel, _avaliado = calcular_cobertura(lista)
    pendentes = criterios_criticos_pendentes(lista)
    motivo = _motivo_inconclusivo(
        pendentes, cobertura, parametros.cobertura_minima_ponderada
    )
    if motivo:
        return DimensaoResultado(
            dimensao=dimensao,
            pontuacao=None,
            classificacao=None,
            cobertura=cobertura,
            conclusiva=False,
            criterios=lista,
            motivo=motivo,
        )
    pontuacao = pontuacao_ponderada(lista)
    if pontuacao is None:
        return DimensaoResultado(
            dimensao=dimensao,
            pontuacao=None,
            classificacao=None,
            cobertura=cobertura,
            conclusiva=False,
            criterios=lista,
            motivo="Sem critérios avaliados aplicáveis.",
        )
    return DimensaoResultado(
        dimensao=dimensao,
        pontuacao=pontuacao,
        classificacao=classificar_dimensao(pontuacao, parametros),
        cobertura=cobertura,
        conclusiva=True,
        criterios=lista,
    )


def _motivo_inconclusivo(
    pendentes: Sequence[ResultadoCriterio],
    cobertura: Decimal,
    minima: Decimal,
) -> str:
    """Descreve por que a dimensão não é conclusiva, ou string vazia."""
    if pendentes:
        ids = ", ".join(criterio.id for criterio in pendentes)
        return f"Critérios críticos pendentes: {ids}."
    if cobertura < minima:
        return (
            f"Cobertura ponderada {cobertura:.4f} abaixo do mínimo {minima}."
        )
    return ""


def pesos_somam_cem(criterios: Sequence[ResultadoCriterio]) -> bool:
    """Indica se os pesos aplicáveis da configuração somam cem."""
    total = sum(
        (
            c.peso
            for c in criterios
            if c.estado is not EstadoCriterio.NAO_APLICAVEL
        ),
        _ZERO,
    )
    return total == _CEM
