"""Agregação de critérios em dimensões do perfil simplificado."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models_base import (
    Dimensao,
    EstadoCriterio,
)
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.models import (
    DimensaoResultadoSimplificada,
    ResultadoCriterio,
)

_ZERO = Decimal(0)

FAIXAS_CLASSIFICACAO: tuple[tuple[str, Decimal], ...] = (
    ("Excelente", Decimal(90)),
    ("Muito bom", Decimal(75)),
    ("Bom", Decimal(60)),
    ("Fraco", Decimal(40)),
    ("Muito fraco", Decimal(0)),
)


def classificar_pontuacao(pontuacao: Decimal | None) -> str | None:
    """Classifica pontuação nas faixas versionadas de 0 a 100."""
    if pontuacao is None:
        return None
    for rotulo, piso in FAIXAS_CLASSIFICACAO:
        if pontuacao >= piso:
            return rotulo
    return FAIXAS_CLASSIFICACAO[-1][0]


def calcular_cobertura(
    criterios: Sequence[ResultadoCriterio],
) -> Decimal:
    """Calcula peso avaliado dividido por peso aplicável, sem arredondar."""
    aplicaveis = [
        criterio
        for criterio in criterios
        if criterio.estado is not EstadoCriterio.NAO_APLICAVEL
    ]
    peso_aplicavel = sum((c.peso for c in aplicaveis), _ZERO)
    if peso_aplicavel <= _ZERO:
        return _ZERO
    peso_avaliado = sum(
        (c.peso for c in aplicaveis if c.avaliado), _ZERO
    )
    return peso_avaliado / peso_aplicavel


def pontuacao_ponderada(
    criterios: Sequence[ResultadoCriterio],
) -> Decimal | None:
    """Calcula a média ponderada dos critérios avaliados ou reprovados."""
    avaliados = [
        criterio
        for criterio in criterios
        if criterio.avaliado
        and criterio.estado is not EstadoCriterio.NAO_APLICAVEL
    ]
    peso_total = sum((c.peso for c in avaliados), _ZERO)
    if peso_total <= _ZERO:
        return None
    total = sum(
        (
            (c.escore if c.escore is not None else _ZERO) * c.peso
            for c in avaliados
        ),
        _ZERO,
    )
    return total / peso_total


def agregar_dimensao(
    dimensao: Dimensao,
    criterios: Sequence[ResultadoCriterio],
    parametros: ParametrosSimplificados,
) -> DimensaoResultadoSimplificada:
    """Agrega critérios aplicando cobertura mínima e mínimo de critérios."""
    lista = tuple(criterios)
    cobertura = calcular_cobertura(lista)
    avaliados = sum(1 for c in lista if c.avaliado)
    motivo = _motivo_inconclusivo(
        cobertura,
        avaliados,
        parametros,
    )
    if motivo:
        return DimensaoResultadoSimplificada(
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
        return DimensaoResultadoSimplificada(
            dimensao=dimensao,
            pontuacao=None,
            classificacao=None,
            cobertura=cobertura,
            conclusiva=False,
            criterios=lista,
            motivo="Sem critérios avaliados aplicáveis.",
        )
    return DimensaoResultadoSimplificada(
        dimensao=dimensao,
        pontuacao=pontuacao,
        classificacao=classificar_pontuacao(pontuacao),
        cobertura=cobertura,
        conclusiva=True,
        criterios=lista,
    )


def _motivo_inconclusivo(
    cobertura: Decimal,
    avaliados: int,
    parametros: ParametrosSimplificados,
) -> str:
    """Descreve por que a dimensão não emite pontuação conclusiva."""
    if avaliados < parametros.minimo_criterios_avaliados:
        return (
            "Menos de "
            f"{parametros.minimo_criterios_avaliados} critérios avaliados."
        )
    if cobertura < parametros.cobertura_minima:
        return (
            f"Cobertura {cobertura:.4f} abaixo do mínimo "
            f"{parametros.cobertura_minima}."
        )
    return ""


__all__ = [
    "FAIXAS_CLASSIFICACAO",
    "agregar_dimensao",
    "calcular_cobertura",
    "classificar_pontuacao",
    "pontuacao_ponderada",
]
