"""Campos-base normalizados dos dados de avaliação."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class DadosBase:
    """Campos de identidade, mercado e fundamentos de ações."""

    ticker: str
    tipo: str = "ACAO"
    subtipo: str = ""
    setor: str | None = None
    subsetor: str | None = None
    segmento: str | None = None
    data_referencia: date | None = None
    preco: Decimal | None = None
    pl: Decimal | None = None
    pvp: Decimal | None = None
    dy: Decimal | None = None
    lpa: Decimal | None = None
    vpa: Decimal | None = None
    roe: Decimal | None = None
    roic: Decimal | None = None
    liquidez_corrente: Decimal | None = None
    div_bruta_pl: Decimal | None = None
    div_liquida_pl: Decimal | None = None
    div_liquida_ebitda: Decimal | None = None
    margem_bruta: Decimal | None = None
    margem_operacional: Decimal | None = None
    margem_liquida: Decimal | None = None
    ebit: Decimal | None = None
    receita: Decimal | None = None
    lucro_liquido: Decimal | None = None
    fcf: Decimal | None = None
    valor_mercado: Decimal | None = None
    volume_medio: Decimal | None = None
    patrimonio: Decimal | None = None
    cotas: Decimal | None = None
    dividendos_12m: Decimal | None = None
    ev_ebit: Decimal | None = None
    anos_lucro_positivo_10: int | None = None
    anos_dividendos_consecutivos: int | None = None
    cagr_lpa_10a: Decimal | None = None
    roe_medio_5a: Decimal | None = None
    margem_operacional_media_5a: Decimal | None = None
    margem_operacional_dispersao: Decimal | None = None
    fcf_lucro_ratio: Decimal | None = None
    cagr_receita_lpa: Decimal | None = None
    previsibilidade_anos_positivos: int | None = None
    serie_lucros_10a: tuple[Decimal | None, ...] = ()
    serie_dividendos_10a: tuple[Decimal | None, ...] = ()
    serie_roe_5a: tuple[Decimal | None, ...] = ()
    serie_margem_operacional_5a: tuple[Decimal | None, ...] = ()
    serie_receita_10a: tuple[Decimal | None, ...] = ()
    moat: Decimal | None = None
    gestao: Decimal | None = None
    compreensibilidade: Decimal | None = None
    previsibilidade: Decimal | None = None
    governanca: Decimal | None = None
    valor_intrinseco: Decimal | None = None
    wacc: Decimal | None = None
    multiplos_sanidade: Decimal | None = None
