"""Cálculos auxiliares de métricas e margens da análise fundamentalista."""

from dataclasses import replace
from decimal import Decimal

from flowscope.application.fundamental_fields import _decimal_campo
from flowscope.application.fundamental_ports import (
    CAMPO_FFO_3M,
    CAMPO_FFO_12M,
    CAMPO_RECEITA_3M,
    CAMPO_RECEITA_12M,
    CAMPO_RENDIMENTOS_3M,
    CAMPO_RENDIMENTOS_12M,
    CampoFundamental,
)
from flowscope.domain.fii import (
    TIPO_EXIBICAO_FII,
    ClassificacaoExibicao,
    MargensFii,
    MetricasFii,
    Quality,
    UltimoDividendo,
    dividendos_ffo,
    dividendos_receita,
    ffo_receita,
    tendencia_margem_ffo,
)


def _recalcular_dividend_yield(
    metricas: MetricasFii | None,
    exibicao: ClassificacaoExibicao,
    cotacao: Decimal | None,
    ultimo_dividendo: UltimoDividendo,
) -> MetricasFii | None:
    """Recalcula o Dividend Yield de FII como ``(último dividendo × 12) / cotação``.

    Mantém as métricas originais (Fundamentus e fallbacks) quando o ativo é
    ``Papel`` ou quando o último dividendo/cotação não está disponível.
    """
    if metricas is None or exibicao.tipo != TIPO_EXIBICAO_FII:
        return metricas
    valor = ultimo_dividendo.valor
    if valor is None or cotacao is None or cotacao == Decimal(0):
        return metricas
    return replace(metricas, dividend_yield=(valor * Decimal(12)) / cotacao)


#: Trimestres usados para anualizar o dividendo de um BDR.
_TRIMESTRES_ANO_BDR = Decimal(4)


def _metricas_bdr(
    metricas: MetricasFii | None,
    cotacao: Decimal | None,
    ultimo_dividendo: UltimoDividendo,
) -> MetricasFii | None:
    """Recalcula o Dividend Yield de BDR como ``(último dividendo × 4) / cotação``.

    Mantém as métricas originais quando o último dividendo ou a cotação estão
    ausentes ou a cotação é zero.
    """
    valor = ultimo_dividendo.valor
    if valor is None or cotacao is None or cotacao == Decimal(0):
        return metricas
    dividend_yield = (valor * _TRIMESTRES_ANO_BDR) / cotacao
    if metricas is None:
        return MetricasFii(
            market_value=None,
            ffo_yield=None,
            dividend_yield=dividend_yield,
            p_ffo=None,
            p_vp=None,
            ffo_momentum=None,
            ffo_trend=None,
            ffo_trend_change=None,
            ffo_payout=None,
            quality=Quality.PARTIAL,
            warnings=(),
            evidence=(),
        )
    return replace(metricas, dividend_yield=dividend_yield)




def _montar_margens(
    dados: dict[str, CampoFundamental], exibicao: ClassificacaoExibicao
) -> MargensFii | None:
    """Monta as razões sobre a receita, apenas para tickers do tipo FII."""
    if exibicao.tipo != TIPO_EXIBICAO_FII:
        return None
    ffo_12m = _decimal_campo(dados, CAMPO_FFO_12M)
    ffo_3m = _decimal_campo(dados, CAMPO_FFO_3M)
    receita_12m = _decimal_campo(dados, CAMPO_RECEITA_12M)
    receita_3m = _decimal_campo(dados, CAMPO_RECEITA_3M)
    rendimentos_12m = _decimal_campo(dados, CAMPO_RENDIMENTOS_12M)
    rendimentos_3m = _decimal_campo(dados, CAMPO_RENDIMENTOS_3M)
    margem_12m = ffo_receita(ffo_12m, receita_12m)
    margem_3m = ffo_receita(ffo_3m, receita_3m)
    return MargensFii(
        ffo_receita_12m=margem_12m,
        ffo_receita_3m=margem_3m,
        dividendos_receita_12m=dividendos_receita(rendimentos_12m, receita_12m),
        dividendos_receita_3m=dividendos_receita(rendimentos_3m, receita_3m),
        dividendos_ffo_12m=dividendos_ffo(rendimentos_12m, ffo_12m),
        dividendos_ffo_3m=dividendos_ffo(rendimentos_3m, ffo_3m),
        ffo_trend=tendencia_margem_ffo(margem_12m.valor, margem_3m.valor),
    )
