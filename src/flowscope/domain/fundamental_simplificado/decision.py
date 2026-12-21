"""Matrizes, confiança e precedência do perfil simplificado."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models_base import (
    Bloqueio,
    Filosofia,
    Recomendacao,
)
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.models import (
    DimensaoResultadoSimplificada,
    PendenciaEssencial,
)

CONFIANCA_INSUFICIENTE = "INSUFICIENTE"
CONFIANCA_BAIXA = "BAIXA"
CONFIANCA_MEDIA = "MEDIA"
CONFIANCA_ALTA = "ALTA"

_ORDEM_CONFIANCA = {
    CONFIANCA_INSUFICIENTE: 0,
    CONFIANCA_BAIXA: 1,
    CONFIANCA_MEDIA: 2,
    CONFIANCA_ALTA: 3,
}
_RECOMENDACOES_POSITIVAS = {
    Recomendacao.OPORTUNIDADE,
    Recomendacao.EXCELENTE,
}


def classificar_confianca_base(
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
    parametros: ParametrosSimplificados,
) -> str:
    """Classifica confiança pela pior cobertura entre as dimensões."""
    if (
        qualidade is None
        or preco is None
        or not qualidade.conclusiva
        or not preco.conclusiva
    ):
        return CONFIANCA_INSUFICIENTE
    pior = min(qualidade.cobertura, preco.cobertura)
    if pior >= parametros.confianca_alta:
        return CONFIANCA_ALTA
    if pior >= parametros.confianca_media:
        return CONFIANCA_MEDIA
    if pior >= parametros.confianca_baixa:
        return CONFIANCA_BAIXA
    return CONFIANCA_INSUFICIENTE


def aplicar_tetos_confianca(base: str, tetos: Sequence[str]) -> str:
    """Aplica o teto mais restritivo à confiança base."""
    final = base
    for teto in tetos:
        if _ORDEM_CONFIANCA.get(teto, 0) < _ORDEM_CONFIANCA.get(final, 0):
            final = teto
    return final


def matriz_graham(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosSimplificados,
) -> Recomendacao:
    """Aplica a matriz de decisão própria de Graham."""
    if qualidade < parametros.qualidade_minima_graham:
        return Recomendacao.EVITAR
    if qualidade >= parametros.qualidade_minima_buffett:
        if preco >= parametros.preco_minimo:
            return _oportunidade(qualidade, preco, parametros)
        return Recomendacao.AGUARDAR
    if preco >= parametros.preco_excepcional_graham:
        return Recomendacao.OPORTUNIDADE
    return Recomendacao.AGUARDAR


def matriz_buffett(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosSimplificados,
) -> Recomendacao:
    """Aplica a matriz de decisão própria de Buffett."""
    if qualidade < parametros.qualidade_minima_buffett:
        return Recomendacao.EVITAR
    if preco >= parametros.preco_minimo:
        return _oportunidade(qualidade, preco, parametros)
    return Recomendacao.AGUARDAR


def _oportunidade(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosSimplificados,
) -> Recomendacao:
    """Distingue oportunidade de excelente nos limites configurados."""
    if (
        qualidade >= parametros.excelente_minimo
        and preco >= parametros.excelente_minimo
    ):
        return Recomendacao.EXCELENTE
    return Recomendacao.OPORTUNIDADE


def matriz_decisao(
    filosofia: Filosofia,
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosSimplificados,
) -> Recomendacao:
    """Despacha a matriz conforme a filosofia."""
    if filosofia is Filosofia.BUFFETT:
        return matriz_buffett(qualidade, preco, parametros)
    return matriz_graham(qualidade, preco, parametros)


def bloqueio_confirmado_evita(
    bloqueios: Sequence[Bloqueio],
) -> Bloqueio | None:
    """Retorna o primeiro bloqueio crítico confirmado que produz Evitar."""
    for bloqueio in bloqueios:
        if (
            bloqueio.aplicavel
            and bloqueio.confirmado
            and bloqueio.critico
            and bloqueio.efeito is Recomendacao.EVITAR
        ):
            return bloqueio
    return None


def dados_impedem_conclusao(
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
) -> bool:
    """Indica se dimensões ausentes ou não conclusivas impedem a matriz."""
    if qualidade is None or preco is None:
        return True
    return not (qualidade.conclusiva and preco.conclusiva)


def _resultado_da_matriz(
    filosofia: Filosofia,
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
    confianca: str,
    pendencias: Sequence[PendenciaEssencial],
    parametros: ParametrosSimplificados,
) -> tuple[Recomendacao, str]:
    """Aplica a matriz e restrições de confiança/pendência."""
    assert qualidade is not None and preco is not None
    assert qualidade.pontuacao is not None and preco.pontuacao is not None
    recomendacao = matriz_decisao(
        filosofia, qualidade.pontuacao, preco.pontuacao, parametros
    )
    if recomendacao in _RECOMENDACOES_POSITIVAS and confianca == CONFIANCA_BAIXA:
        return Recomendacao.INCONCLUSIVO, "dados_insuficientes"
    if recomendacao is Recomendacao.EXCELENTE and (
        confianca != CONFIANCA_ALTA
        or any(p.bloqueia_excelente for p in pendencias)
    ):
        return Recomendacao.OPORTUNIDADE, ""
    return recomendacao, ""


def decidir_recomendacao_simplificada(
    filosofia: Filosofia,
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
    confianca: str,
    bloqueios: Sequence[Bloqueio] = (),
    pendencias: Sequence[PendenciaEssencial] = (),
    parametros: ParametrosSimplificados | None = None,
) -> tuple[Recomendacao, str]:
    """Aplica precedência e retorna recomendação e motivo de inconclusão."""
    from flowscope.domain.fundamental_simplificado.config import GB_SIMPLE_V1

    parametros = parametros or GB_SIMPLE_V1
    if bloqueio_confirmado_evita(bloqueios) is not None:
        return Recomendacao.EVITAR, ""
    if any(p.impeditiva for p in pendencias):
        return Recomendacao.INCONCLUSIVO, "dados_essenciais_ausentes"
    if (
        confianca == CONFIANCA_INSUFICIENTE
        or dados_impedem_conclusao(qualidade, preco)
    ):
        return Recomendacao.INCONCLUSIVO, "dados_insuficientes"
    return _resultado_da_matriz(
        filosofia, qualidade, preco, confianca, pendencias, parametros
    )


__all__ = [
    "CONFIANCA_ALTA",
    "CONFIANCA_BAIXA",
    "CONFIANCA_INSUFICIENTE",
    "CONFIANCA_MEDIA",
    "aplicar_tetos_confianca",
    "bloqueio_confirmado_evita",
    "classificar_confianca_base",
    "decidir_recomendacao_simplificada",
    "matriz_buffett",
    "matriz_decisao",
    "matriz_graham",
]
