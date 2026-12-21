"""Porta de obtenção de séries históricas anuais e degradação sem fonte."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Protocol, runtime_checkable

from flowscope.domain.fundamental.dados import DadosAvaliacao


@dataclass(frozen=True)
class SeriesHistoricas:
    """Séries anuais necessárias aos critérios históricos."""

    lucros_10a: tuple[Decimal | None, ...] = ()
    dividendos_10a: tuple[Decimal | None, ...] = ()
    roe_5a: tuple[Decimal | None, ...] = ()
    margens_operacionais_5a: tuple[Decimal | None, ...] = ()
    receita_10a: tuple[Decimal | None, ...] = ()
    fcf_lucro_5a: tuple[Decimal | None, ...] = ()
    quantidade_acoes: tuple[Decimal | None, ...] = ()
    fonte: str = ""


@runtime_checkable
class SeriesHistoricasProvider(Protocol):
    """Contrato de uma fonte de séries históricas anuais."""

    def obter(
        self: "SeriesHistoricasProvider", ticker: str, reference_date: date | None
    ) -> SeriesHistoricas | None:
        """Retorna as séries disponíveis, ou ``None`` sem fonte."""
        ...


class SemFonteSeriesHistoricas:
    """Implementação provisória que nunca simula séries ausentes."""

    def obter(
        self: "SemFonteSeriesHistoricas",
        ticker: str,
        reference_date: date | None,
    ) -> SeriesHistoricas | None:
        """Retorna ``None`` para manter critérios históricos em SEM_DADOS."""
        del ticker, reference_date
        return None


def aplicar_series_historicas(
    dados: DadosAvaliacao,
    provider: SeriesHistoricasProvider | None,
) -> DadosAvaliacao:
    """Incorpora séries quando a fonte existe; caso contrário registra limitação."""
    if provider is None:
        return replace(
            dados,
            limitacoes=(
                *dados.limitacoes,
                "Fonte de séries históricas anuais indisponível.",
            ),
        )
    try:
        series = provider.obter(dados.ticker, dados.data_referencia)
    except Exception:
        series = None
    if series is None:
        return replace(
            dados,
            limitacoes=(
                *dados.limitacoes,
                "Fonte de séries históricas anuais indisponível.",
            ),
        )
    fontes = (series.fonte,) if series.fonte else dados.fontes
    return replace(
        dados,
        serie_lucros_10a=series.lucros_10a or dados.serie_lucros_10a,
        serie_dividendos_10a=series.dividendos_10a
        or dados.serie_dividendos_10a,
        serie_roe_5a=series.roe_5a or dados.serie_roe_5a,
        serie_margem_operacional_5a=series.margens_operacionais_5a
        or dados.serie_margem_operacional_5a,
        serie_receita_10a=series.receita_10a or dados.serie_receita_10a,
        fontes=tuple(dict.fromkeys((*dados.fontes, *fontes))),
    )


def series_para_entradas(series: SeriesHistoricas) -> Mapping[str, object]:
    """Serializa séries para fins de rastreabilidade."""
    return {
        "lucros_10a": series.lucros_10a,
        "dividendos_10a": series.dividendos_10a,
        "roe_5a": series.roe_5a,
        "margens_operacionais_5a": series.margens_operacionais_5a,
        "receita_10a": series.receita_10a,
        "fonte": series.fonte,
    }
