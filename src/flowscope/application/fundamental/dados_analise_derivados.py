"""Derivações do pacote de avaliação a partir de ``AnaliseFundamental``."""

from decimal import Decimal

from flowscope.domain.fii import AnaliseFundamental, TipoAtivo
from flowscope.domain.fundamental.valuation import valor_intrinseco_por_lpa

_ZERO = Decimal(0)
_UM = Decimal(1)
_SUBTIPOS_FII_POR_ROTULO = {
    "tijolo": "tijolo",
    "papel": "papel",
    "hibrido": "hibrido",
    "híbrido": "hibrido",
    "fiagro": "fiagro",
    "fiinfra": "fiinfra",
}
_TIPOS_POR_ROTULO = {
    "Papel": "ACAO",
    "FII": "FII",
    "BDR": "BDR",
    "ETF": "ETF",
}


def tipo_avaliacao(analise: AnaliseFundamental) -> str:
    """Traduz o tipo de ativo existente para a classe da avaliação."""
    tipo = analise.classificacao.tipo
    mapa = {
        TipoAtivo.ACAO: "ACAO",
        TipoAtivo.BDR: "BDR",
        TipoAtivo.ETF: "ETF",
        TipoAtivo.FII: "FII",
    }
    if tipo in mapa:
        return mapa[tipo]
    exibicao = analise.classificacao_exibicao
    if exibicao is not None:
        return _TIPOS_POR_ROTULO.get(exibicao.tipo, "DESCONHECIDO")
    return "DESCONHECIDO"


def _sub_tipo_exibicao(analise: AnaliseFundamental) -> str:
    exibicao = analise.classificacao_exibicao
    if exibicao is None or not exibicao.sub_tipo:
        return ""
    rotulo = str(exibicao.sub_tipo).split(":", 1)[0].strip().casefold()
    return _SUBTIPOS_FII_POR_ROTULO.get(rotulo, "")


def subtipo(analise: AnaliseFundamental) -> str:
    """Normaliza o subtipo de classificação para o motor."""
    subtipo = analise.classificacao.sub_tipo
    if subtipo is not None:
        valor = str(getattr(subtipo, "value", subtipo))
        if valor and valor != "desconhecido":
            return valor
    return _sub_tipo_exibicao(analise)


def setor_subsetor(
    analise: AnaliseFundamental, tipo: str
) -> tuple[str | None, str | None]:
    """Recupera setor/subsetor do rótulo de exibição quando não persistidos."""
    if analise.setor is not None or tipo != "ACAO":
        return analise.setor, None
    exibicao = analise.classificacao_exibicao
    if exibicao is None or not exibicao.sub_tipo:
        return analise.setor, None
    partes = [parte.strip() for parte in exibicao.sub_tipo.split(",")]
    setor = partes[1] if len(partes) > 1 and partes[1] else None
    subsetor = partes[2] if len(partes) > 2 and partes[2] else None
    return setor, subsetor


def p_vp(analise: AnaliseFundamental) -> Decimal | None:
    """Obtém P/VP das métricas quando disponível."""
    return analise.metricas.p_vp if analise.metricas is not None else None


def dy(analise: AnaliseFundamental) -> Decimal | None:
    """Obtém Dividend Yield das métricas quando disponível."""
    return analise.metricas.dividend_yield if analise.metricas is not None else None


def valor_mercado(analise: AnaliseFundamental) -> Decimal | None:
    """Obtém valor de mercado ou deriva de preço e cotas disponíveis."""
    if analise.metricas is not None and analise.metricas.market_value is not None:
        return analise.metricas.market_value
    if analise.cotacao is None or analise.cotas is None:
        return None
    return analise.cotacao * analise.cotas


def cobertura_ffo(
    analise: AnaliseFundamental, subtipo_: str
) -> Decimal | None:
    """Obtém cobertura de distribuições existente sem presumir FFO para papel."""
    if subtipo_ in ("tijolo", "hibrido") and analise.margens is not None:
        margem = analise.margens.dividendos_ffo_12m.valor
        if margem is not None:
            return margem
    return analise.metricas.ffo_payout if analise.metricas is not None else None


def dy_cobertura(analise: AnaliseFundamental) -> bool | None:
    """Confirma cobertura do DY pelo payout corrente derivado de DY x P/L."""
    valor_dy = dy(analise)
    if (
        valor_dy is None
        or analise.p_l is None
        or analise.p_l <= _ZERO
        or valor_dy < _ZERO
    ):
        return None
    return valor_dy * analise.p_l <= _UM


def haircut_vacancia(
    analise: AnaliseFundamental, subtipo_: str
) -> Decimal | None:
    """Usa a vacância reportada como haircut parcial versionado do NAV."""
    if subtipo_ not in ("tijolo", "hibrido") or analise.vacancia_media is None:
        return None
    return min(max(analise.vacancia_media, _ZERO), _UM)


def valor_intrinseco(analise: AnaliseFundamental, tipo: str) -> Decimal | None:
    """Deriva valor intrínseco por GB_VALUATION_V1 para ações e BDRs."""
    if tipo not in ("ACAO", "BDR"):
        return None
    return valor_intrinseco_por_lpa(analise.lpa)
