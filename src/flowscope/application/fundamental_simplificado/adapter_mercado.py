"""Mercado, múltiplos e dividendos no adaptador simplificado."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fii import AnaliseFundamental

_ZERO = Decimal(0)


def valor_mercado(analise: AnaliseFundamental) -> tuple[Decimal | None, bool]:
    """Obtém valor de mercado, derivando de preço × cotas quando possível."""
    if analise.metricas is not None and analise.metricas.market_value is not None:
        return analise.metricas.market_value, False
    if analise.cotacao is None or analise.cotas is None:
        return None, False
    return analise.cotacao * analise.cotas, True


def pvp(analise: AnaliseFundamental) -> tuple[Decimal | None, bool]:
    """Obtém P/VP das métricas ou deriva de preço e VP por cota."""
    if analise.metricas is not None and analise.metricas.p_vp is not None:
        return analise.metricas.p_vp, False
    if (
        analise.cotacao is None
        or analise.vp_cota is None
        or analise.vp_cota <= _ZERO
    ):
        return None, False
    return analise.cotacao / analise.vp_cota, True


def dy(analise: AnaliseFundamental) -> tuple[Decimal | None, bool]:
    """Obtém Dividend Yield ou deriva de dividendos por cota e preço."""
    if analise.metricas is not None and analise.metricas.dividend_yield is not None:
        return analise.metricas.dividend_yield, False
    if (
        analise.dividendos_12m_por_cota is None
        or analise.cotacao is None
        or analise.cotacao <= _ZERO
    ):
        return None, False
    return analise.dividendos_12m_por_cota / analise.cotacao, True


def dividendos_12m(
    analise: AnaliseFundamental, classe: str, valor_mercado_: Decimal | None
) -> tuple[Decimal | None, bool]:
    """Obtém distribuições 12m por cota × cotas ou DY × valor de mercado."""
    if analise.dividendos_12m_por_cota is not None and analise.cotas is not None:
        return analise.dividendos_12m_por_cota * analise.cotas, False
    if classe in ("ACAO", "BDR") and valor_mercado_ is not None:
        dy_ = analise.metricas.dividend_yield if analise.metricas else None
        if dy_ is not None:
            return dy_ * valor_mercado_, True
    return None, False


def p_ffo(
    analise: AnaliseFundamental,
    ffo_12m_: Decimal | None,
    valor_mercado_: Decimal | None,
) -> tuple[Decimal | None, bool]:
    """Obtém P/FFO das métricas ou deriva de valor de mercado e FFO."""
    if analise.metricas is not None and analise.metricas.p_ffo is not None:
        return analise.metricas.p_ffo, False
    if ffo_12m_ is not None and ffo_12m_ != _ZERO and valor_mercado_ is not None:
        return valor_mercado_ / ffo_12m_, True
    return None, False


__all__ = [
    "dividendos_12m",
    "dy",
    "p_ffo",
    "pvp",
    "valor_mercado",
]
