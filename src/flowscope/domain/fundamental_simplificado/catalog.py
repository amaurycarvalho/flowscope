"""Curvas, pesos e definições versionadas do perfil simplificado."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from flowscope.domain.fundamental.models_base import Dimensao, Filosofia

_ZERO = Decimal(0)
_CEM = Decimal(100)


def _pontos(*itens: tuple[str, str]) -> tuple[tuple[Decimal, Decimal], ...]:
    """Retorna pares textuais convertidos em pontos decimais da curva."""
    return tuple((Decimal(x), Decimal(y)) for x, y in itens)


CURVA_LIQUIDEZ_CORRENTE = _pontos(
    ("0.5", "0"), ("1", "50"), ("1.5", "75"), ("2", "100")
)
CURVA_ENDIVIDAMENTO = _pontos(
    ("0", "100"), ("0.3", "100"), ("0.5", "80"), ("1", "40"), ("1.5", "0")
)
CURVA_ROE = _pontos(
    ("-1", "0"), ("0", "0"), ("0.08", "40"), ("0.12", "75"), ("0.15", "100")
)
CURVA_ROIC = _pontos(
    ("-1", "0"), ("0", "0"), ("0.08", "40"), ("0.12", "100")
)
CURVA_MARGEM_OPERACIONAL = _pontos(
    ("-1", "0"), ("0", "0"), ("0.05", "40"), ("0.10", "70"), ("0.15", "100")
)
CURVA_MARGEM_LIQUIDA = _pontos(
    ("-1", "0"), ("0", "0"), ("0.03", "40"), ("0.06", "70"), ("0.10", "100")
)
CURVA_VALOR_MERCADO = _pontos(
    ("0", "0"), ("50000000", "0"), ("300000000", "60"), ("1000000000", "100")
)
CURVA_VOLUME_MEDIO = _pontos(
    ("0", "0"), ("100000", "0"), ("1000000", "60"), ("5000000", "100")
)
CURVA_MARGEM_SEGURANCA = _pontos(
    ("-1", "0"), ("0", "0"), ("0.15", "50"), ("0.30", "100")
)
CURVA_PL = _pontos(("0", "100"), ("15", "100"), ("20", "50"), ("30", "0"))
CURVA_PVP = _pontos(("0", "100"), ("1", "100"), ("1.5", "75"), ("3", "0"))
CURVA_DY = _pontos(("0", "0"), ("0.03", "60"), ("0.06", "100"))
CURVA_VACANCIA = _pontos(
    ("0", "100"), ("0.05", "70"), ("0.15", "30"), ("0.30", "0")
)
CURVA_COBERTURA_FFO = _pontos(
    ("0", "100"), ("0.8", "100"), ("1", "50"), ("1.5", "0")
)
CURVA_CAP_RATE = _pontos(
    ("0", "0"), ("0.04", "30"), ("0.06", "60"), ("0.08", "85"), ("0.10", "100")
)
CURVA_FFO_RECEITA = _pontos(
    ("-1", "0"), ("0", "0"), ("0.5", "50"), ("0.75", "80"), ("1", "100")
)
CURVA_QTD_IMOVEIS = _pontos(
    ("0", "0"), ("1", "25"), ("3", "50"), ("5", "75"), ("10", "100")
)
CURVA_P_FFO = _pontos(("0", "100"), ("8", "100"), ("12", "60"), ("20", "0"))


@dataclass(frozen=True)
class CriterioSimplificadoDef:
    """Definição auditável de um critério atômico do perfil simplificado."""

    id: str
    nome: str
    filosofia: Filosofia
    dimensao: Dimensao
    peso: Decimal
    formula: str
    justificativa: str
    pontos: tuple[tuple[Decimal, Decimal], ...] = ()
    critico: bool = False


def definicoes_graham_acoes() -> tuple[CriterioSimplificadoDef, ...]:
    """Retorna os critérios atômicos de Graham para ações não financeiras."""
    fil = Filosofia.GRAHAM
    qual = Dimensao.QUALIDADE
    preco = Dimensao.PRECO
    return (
        CriterioSimplificadoDef(
            "gbs_g_liquidez_corrente", "Liquidez corrente", fil, qual,
            Decimal("17.5"), "liquidez_corrente", "Solidez de curto prazo.",
            CURVA_LIQUIDEZ_CORRENTE,
        ),
        CriterioSimplificadoDef(
            "gbs_g_endividamento", "Endividamento", fil, qual,
            Decimal("17.5"), "dívida líquida/PL (fallback dívida bruta/PL)",
            "Alavancagem financeira.", CURVA_ENDIVIDAMENTO,
        ),
        CriterioSimplificadoDef(
            "gbs_g_roe", "ROE", fil, qual, Decimal(12), "roe",
            "Rentabilidade sobre o patrimônio.", CURVA_ROE,
        ),
        CriterioSimplificadoDef(
            "gbs_g_roic", "ROIC", fil, qual, Decimal(12), "roic",
            "Retorno sobre o capital investido.", CURVA_ROIC,
        ),
        CriterioSimplificadoDef(
            "gbs_g_margem_operacional", "Margem operacional", fil, qual,
            Decimal(6), "margem_operacional",
            "Eficiência operacional.", CURVA_MARGEM_OPERACIONAL,
        ),
        CriterioSimplificadoDef(
            "gbs_g_margem_liquida", "Margem líquida", fil, qual, Decimal(5),
            "margem_liquida", "Conversão de receita em lucro.",
            CURVA_MARGEM_LIQUIDA,
        ),
        CriterioSimplificadoDef(
            "gbs_g_valor_mercado", "Valor de mercado", fil, qual,
            Decimal("7.5"), "preço × cotas",
            "Escala e liquidez de mercado.", CURVA_VALOR_MERCADO,
        ),
        CriterioSimplificadoDef(
            "gbs_g_volume_medio", "Volume médio", fil, qual, Decimal("7.5"),
            "volume_medio", "Liquidez negociada.", CURVA_VOLUME_MEDIO,
        ),
        CriterioSimplificadoDef(
            "gbs_g_condicao_ebit", "EBIT corrente positivo", fil, qual,
            Decimal("7.5"), "EBIT > 0",
            "Aproximação de resiliência operacional corrente.",
        ),
        CriterioSimplificadoDef(
            "gbs_g_condicao_lucro", "Lucro corrente positivo", fil, qual,
            Decimal("7.5"), "lucro_líquido > 0",
            "Aproximação de resiliência corrente.",
        ),
        CriterioSimplificadoDef(
            "gbs_g_margem_graham", "Margem de segurança Graham", fil, preco,
            Decimal(45), "(sqrt(22,5 × LPA × VPA) − preço) / Graham Number",
            "Margem de segurança clássica de Graham.",
            CURVA_MARGEM_SEGURANCA,
        ),
        CriterioSimplificadoDef(
            "gbs_g_pl", "P/L", fil, preco, Decimal(25), "preço / LPA",
            "Múltiplo de lucro clássico.", CURVA_PL,
        ),
        CriterioSimplificadoDef(
            "gbs_g_pvp", "P/VP", fil, preco, Decimal(20), "preço / VPA",
            "Múltiplo patrimonial clássico.", CURVA_PVP,
        ),
        CriterioSimplificadoDef(
            "gbs_g_dy_coberto", "Dividend Yield com cobertura", fil, preco,
            Decimal(10), "DY com dividendos 12m cobertos pelo lucro corrente",
            "Rendimento sustentável.", CURVA_DY,
        ),
    )


def definicoes_buffett_acoes() -> tuple[CriterioSimplificadoDef, ...]:
    """Retorna os critérios atômicos de Buffett para ações não financeiras."""
    fil = Filosofia.BUFFETT
    qual = Dimensao.QUALIDADE
    preco = Dimensao.PRECO
    return (
        CriterioSimplificadoDef(
            "gbs_b_roe", "ROE", fil, qual, Decimal(25), "roe",
            "Rentabilidade consistente.", CURVA_ROE,
        ),
        CriterioSimplificadoDef(
            "gbs_b_roic", "ROIC", fil, qual, Decimal(30), "roic vs 12%",
            "Referência simplificada de retorno sobre capital.",
            CURVA_ROIC,
        ),
        CriterioSimplificadoDef(
            "gbs_b_margem_operacional", "Margem operacional", fil, qual,
            Decimal(20), "margem_operacional",
            "Eficiência e resiliência operacional.",
            CURVA_MARGEM_OPERACIONAL,
        ),
        CriterioSimplificadoDef(
            "gbs_b_endividamento", "Endividamento", fil, qual, Decimal(15),
            "dívida líquida/PL (fallback dívida bruta/PL)",
            "Endividamento sustentável.", CURVA_ENDIVIDAMENTO,
        ),
        CriterioSimplificadoDef(
            "gbs_b_condicao_ebit", "EBIT corrente positivo", fil, qual,
            Decimal(4), "EBIT > 0",
            "Aproximação de resiliência operacional corrente.",
        ),
        CriterioSimplificadoDef(
            "gbs_b_condicao_lucro", "Lucro corrente positivo", fil, qual,
            Decimal(3), "lucro_líquido > 0",
            "Aproximação de resiliência corrente.",
        ),
        CriterioSimplificadoDef(
            "gbs_b_condicao_receita", "Receita corrente positiva", fil, qual,
            Decimal(3), "receita > 0",
            "Aproximação de atividade operacional corrente.",
        ),
        CriterioSimplificadoDef(
            "gbs_b_valor_estimado", "Desconto sobre LPA / taxa exigida",
            fil, preco, Decimal(70),
            "(LPA / taxa_exigida − preço) / (LPA / taxa_exigida)",
            "Proxy de capitalização de lucro, não DCF.",
            CURVA_MARGEM_SEGURANCA,
        ),
        CriterioSimplificadoDef(
            "gbs_b_pl", "P/L", fil, preco, Decimal(20), "preço / LPA",
            "Múltiplo de lucro de sanidade.", CURVA_PL,
        ),
        CriterioSimplificadoDef(
            "gbs_b_pvp", "P/VP", fil, preco, Decimal(10), "preço / VPA",
            "Múltiplo patrimonial de sanidade.", CURVA_PVP,
        ),
    )


def definicoes_fii_tijolo(
    filosofia: Filosofia,
) -> tuple[CriterioSimplificadoDef, ...]:
    """Retorna o scorecard único de FII de tijolo para a filosofia."""
    qual = Dimensao.QUALIDADE
    preco = Dimensao.PRECO
    return (
        CriterioSimplificadoDef(
            "gbs_ft_vacancia", "Vacância", filosofia, qual, Decimal(30),
            "vacancia_media", "Ocupação dos imóveis.", CURVA_VACANCIA,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_cobertura_ffo",
            "Cobertura das distribuições pelo FFO", filosofia, qual,
            Decimal(30), "dividendos_12m / FFO 12m",
            "Sustentabilidade das distribuições.", CURVA_COBERTURA_FFO,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_porte", "Porte", filosofia, qual, Decimal("7.5"),
            "preço × cotas", "Escala do fundo.", CURVA_VALOR_MERCADO,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_liquidez", "Liquidez", filosofia, qual, Decimal("7.5"),
            "volume_medio", "Liquidez negociada.", CURVA_VOLUME_MEDIO,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_cap_rate", "Cap rate", filosofia, qual, Decimal("7.5"),
            "cap_rate", "Rendimento imobiliário reportado.", CURVA_CAP_RATE,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_geracao_operacional", "Geração operacional", filosofia,
            qual, Decimal("7.5"), "FFO 12m / receita 12m",
            "Conversão operacional.", CURVA_FFO_RECEITA,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_qtd_imoveis", "Quantidade de imóveis", filosofia, qual,
            Decimal(10), "qtd_imoveis",
            "Aproximação de escala e diversificação.", CURVA_QTD_IMOVEIS,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_nav_desconto", "Desconto sobre NAV ajustado parcial",
            filosofia, preco, Decimal(40),
            "(NAV ajustado parcial − preço) / NAV ajustado parcial",
            "Desconto sobre NAV ajustado por vacância.",
            CURVA_MARGEM_SEGURANCA,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_p_ffo", "P/FFO", filosofia, preco, Decimal(35),
            "valor de mercado / FFO 12m", "Múltiplo de FFO.", CURVA_P_FFO,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_pvp", "P/VP", filosofia, preco, Decimal(15),
            "preço / VP por cota", "Múltiplo patrimonial.", CURVA_PVP,
        ),
        CriterioSimplificadoDef(
            "gbs_ft_dy_coberto", "Dividend Yield com cobertura", filosofia,
            preco, Decimal(10), "DY com cobertura FFO válida",
            "Rendimento coberto.", CURVA_DY,
        ),
    )


def pesos_somam_cem(definicoes: tuple[CriterioSimplificadoDef, ...]) -> bool:
    """Indica se os pesos aplicáveis das definições somam cem por dimensão."""
    totais: dict[Dimensao, Decimal] = {}
    for definicao in definicoes:
        totais[definicao.dimensao] = totais.get(
            definicao.dimensao, _ZERO
        ) + definicao.peso
    return bool(totais) and all(total == _CEM for total in totais.values())


__all__ = [
    "CURVA_CAP_RATE",
    "CURVA_COBERTURA_FFO",
    "CURVA_DY",
    "CURVA_ENDIVIDAMENTO",
    "CURVA_FFO_RECEITA",
    "CURVA_LIQUIDEZ_CORRENTE",
    "CURVA_MARGEM_LIQUIDA",
    "CURVA_MARGEM_OPERACIONAL",
    "CURVA_MARGEM_SEGURANCA",
    "CURVA_PL",
    "CURVA_PVP",
    "CURVA_P_FFO",
    "CURVA_QTD_IMOVEIS",
    "CURVA_ROE",
    "CURVA_ROIC",
    "CURVA_VACANCIA",
    "CURVA_VALOR_MERCADO",
    "CURVA_VOLUME_MEDIO",
    "CriterioSimplificadoDef",
    "definicoes_buffett_acoes",
    "definicoes_fii_tijolo",
    "definicoes_graham_acoes",
    "pesos_somam_cem",
]
