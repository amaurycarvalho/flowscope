"""Modelos de domínio da análise fundamentalista de FIIs.

Reúne as observações normalizadas produzidas pelos adapters (patrimônio, FFO e
preço de mercado) e o resultado agregado por ticker consumido pela camada de
apresentação.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from flowscope.domain.fii.classification import (
    ClassificacaoAtivo,
    ClassificacaoExibicao,
)
from flowscope.domain.fii.classification_faixas import (
    ClasseCotistas,
    ClassePatrimonio,
    ClasseRiscoFechamento,
    ClasseShorts,
    TendenciaFfo,
)
from flowscope.domain.fii.dividends import UltimoDividendo
from flowscope.domain.fii.guidance import Guidance
from flowscope.domain.fii.metrics import MetricasFii, ResultadoMargem


@dataclass(frozen=True)
class PatrimonioFii:
    """Patrimônio líquido, cotas e cotistas de um FII na data de referência."""

    reference_date: date
    net_asset_value: Decimal
    shares_outstanding: Decimal
    cotistas: int | None
    fonte: str
    vp_cota: Decimal | None = None


@dataclass(frozen=True)
class FfoObservacao:
    """FFO dos últimos 12 e 3 meses, conforme reportado pela fonte."""

    ffo_12m: Decimal
    ffo_3m: Decimal
    fonte: str
    metodologia: str = "SOURCE_REPORTED"


@dataclass(frozen=True)
class PrecoObservacao:
    """Último preço de fechamento disponível até a data de referência."""

    preco: Decimal
    data_preco: date
    fonte: str


@dataclass(frozen=True)
class MargensFii:
    """Razões de FFO, dividendos e receita exibidas na tabela de Fundamentos."""

    ffo_receita_12m: ResultadoMargem
    ffo_receita_3m: ResultadoMargem
    dividendos_receita_12m: ResultadoMargem
    dividendos_receita_3m: ResultadoMargem
    dividendos_ffo_12m: ResultadoMargem
    dividendos_ffo_3m: ResultadoMargem
    ffo_trend: TendenciaFfo | None = None


@dataclass(frozen=True)
class MetricasShort:
    """Métricas de *short interest* exibidas na tabela de Fundamentos.

    Reúne a magnitude relativa (``shorts_pct``), a classificação do volume de
    shorts, o Short Interest Ratio (``sir``) e a classificação do risco de
    fechamento. Cada campo é independente: a ausência de um insumo não impede
    os demais.
    """

    shorts_pct: Decimal | None = None
    volume_shorts: ClasseShorts | None = None
    sir: Decimal | None = None
    risco_fechamento: ClasseRiscoFechamento | None = None


@dataclass(frozen=True)
class AnaliseFundamental:
    """Resultado da análise fundamentalista de um ticker da watchlist."""

    ticker: str
    nome: str | None
    classificacao: ClassificacaoAtivo
    ultimo_dividendo: UltimoDividendo
    dividendos_12m_por_cota: Decimal | None
    metricas: MetricasFii | None
    margens: MargensFii | None = None
    short: MetricasShort | None = None
    cotacao: Decimal | None = None
    vp_cota: Decimal | None = None
    p_l: Decimal | None = None
    classificacao_exibicao: ClassificacaoExibicao | None = None
    cotas: Decimal | None = None
    cotistas: int | None = None
    patrimonio: Decimal | None = None
    classe_cotistas: ClasseCotistas | None = None
    classe_patrimonio: ClassePatrimonio | None = None
    data_referencia: date | None = None
    lpa: Decimal | None = None
    roe: Decimal | None = None
    roic: Decimal | None = None
    margem_bruta: Decimal | None = None
    margem_operacional: Decimal | None = None
    margem_liquida: Decimal | None = None
    liquidez_corrente: Decimal | None = None
    div_bruta_pl: Decimal | None = None
    div_liquida_pl: Decimal | None = None
    div_liquida_ebitda: Decimal | None = None
    ebit: Decimal | None = None
    receita: Decimal | None = None
    lucro_liquido: Decimal | None = None
    volume_medio: Decimal | None = None
    ev_ebit: Decimal | None = None
    cap_rate: Decimal | None = None
    vacancia_media: Decimal | None = None
    qtd_imoveis: int | None = None
    preco_tipico: Decimal | None = None
    pct_preco_tipico: Decimal | None = None
    indexadores: dict[str, Decimal] = field(default_factory=dict)
    cnpj: str | None = None
    razao_social: str | None = None
    nome_administrador: str | None = None
    cnpj_administrador: str | None = None
    nome_gestor: str | None = None
    cnpj_gestor: str | None = None
    bdr_nivel: str | None = None
    bdr_observacao: str | None = None
    nome_depositario: str | None = None
    nome_empresa_bdr: str | None = None
    isin: str | None = None
    pais_origem: str | None = None
    setor: str | None = None
    situacao_cadastral: str | None = None
    auditor: str | None = None
    guidance: Guidance | None = None
    avisos: tuple[str, ...] = ()
    erro: str | None = None

    @property
    def bdr_pais_origem(self: "AnaliseFundamental") -> str | None:
        """Alias prefixado do país de origem do BDR."""
        return self.pais_origem

    @property
    def bdr_setor(self: "AnaliseFundamental") -> str | None:
        """Alias prefixado do setor do BDR."""
        return self.setor

    @property
    def bdr_situacao_cadastral(self: "AnaliseFundamental") -> str | None:
        """Alias prefixado da situação cadastral do BDR."""
        return self.situacao_cadastral

    @property
    def bdr_auditor(self: "AnaliseFundamental") -> str | None:
        """Alias prefixado do auditor do BDR."""
        return self.auditor
