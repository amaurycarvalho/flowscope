"""Identidade e classificação no adaptador simplificado."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fii import AnaliseFundamental, TipoAtivo

_ZERO = Decimal(0)
_TIPOS = {
    TipoAtivo.ACAO: "ACAO",
    TipoAtivo.BDR: "BDR",
    TipoAtivo.ETF: "ETF",
    TipoAtivo.FII: "FII",
}
_TIPOS_ROTULO = {
    "Papel": "ACAO",
    "FII": "FII",
    "BDR": "BDR",
    "ETF": "ETF",
}
_SUBTIPOS = {
    "tijolo": "tijolo",
    "papel": "papel",
    "hibrido": "hibrido",
    "híbrido": "hibrido",
    "fiagro": "fiagro",
    "fiinfra": "fiinfra",
}


def tipo(analise: AnaliseFundamental) -> str:
    """Traduz o tipo de ativo existente para a classe da avaliação."""
    direto = _TIPOS.get(analise.classificacao.tipo)
    if direto is not None:
        return direto
    exibicao = analise.classificacao_exibicao
    if exibicao is not None:
        return _TIPOS_ROTULO.get(exibicao.tipo, "DESCONHECIDO")
    return "DESCONHECIDO"


def _subtipo_exibicao(analise: AnaliseFundamental) -> str:
    """Recupera subtipo normalizado do rótulo de exibição."""
    exibicao = analise.classificacao_exibicao
    if exibicao is None or not exibicao.sub_tipo:
        return ""
    rotulo = str(exibicao.sub_tipo).split(":", 1)[0].strip().casefold()
    return _SUBTIPOS.get(rotulo, "")


def subtipo(analise: AnaliseFundamental) -> str:
    """Normaliza o subtipo de classificação sem alterar a análise."""
    subtipo_original = analise.classificacao.sub_tipo
    if subtipo_original is not None:
        valor = str(getattr(subtipo_original, "value", subtipo_original))
        if valor and valor != "desconhecido":
            return valor
    return _subtipo_exibicao(analise)


def setor_subsetor(
    analise: AnaliseFundamental, classe: str
) -> tuple[str | None, str | None]:
    """Recupera setor/subsetor do rótulo de exibição quando aplicável."""
    if analise.setor is not None or classe != "ACAO":
        return analise.setor, None
    exibicao = analise.classificacao_exibicao
    if exibicao is None or not exibicao.sub_tipo:
        return analise.setor, None
    partes = [parte.strip() for parte in exibicao.sub_tipo.split(",")]
    setor = partes[1] if len(partes) > 1 and partes[1] else None
    subsetor = partes[2] if len(partes) > 2 and partes[2] else None
    return setor, subsetor


def fontes(analise: AnaliseFundamental) -> tuple[str, ...]:
    """Reúne fontes rastreáveis das métricas da análise."""
    itens: list[str] = []
    if analise.metricas is not None:
        for evidencia in analise.metricas.evidence:
            itens.extend(evidencia.sources)
    if not itens:
        itens.append("ANALISE_FUNDAMENTAL")
    return tuple(dict.fromkeys(itens))


def patrimonio(analise: AnaliseFundamental) -> Decimal | None:
    """Obtém patrimônio direto ou derivado de VP por cota × cotas."""
    if analise.patrimonio is not None:
        return analise.patrimonio
    if analise.vp_cota is not None and analise.cotas is not None:
        return analise.vp_cota * analise.cotas
    return None


__all__ = [
    "fontes",
    "patrimonio",
    "setor_subsetor",
    "subtipo",
    "tipo",
]
