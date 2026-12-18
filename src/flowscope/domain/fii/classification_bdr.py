"""Interpretação do resultado da validação B3/CVM para classificação de BDRs."""

from collections.abc import Mapping

from flowscope.domain.fii.classification import (
    ClassificacaoAtivo,
    FonteClassificacao,
    TipoAtivo,
)
from flowscope.domain.fii.classification_fundo_cvm import (
    _chamar_resolver,
    _texto_norm,
)


def classificar_bdr(
    ticker: str, resolver_bdr: object | None
) -> "ClassificacaoAtivo":
    """Valida BDR com B3/CVM e cai no heurístico de sufixo em falha/inconclusão."""
    if resolver_bdr is not None:
        resultado = _chamar_resolver(resolver_bdr, ticker)
        interpretado = _interpretar_classificacao_bdr(resultado, ticker)
        if interpretado is not None:
            return interpretado
    return ClassificacaoAtivo(
        ticker=ticker,
        tipo=TipoAtivo.BDR,
        sub_tipo=None,
        fonte=FonteClassificacao.HEURISTICA,
    )

def _interpretar_classificacao_bdr(
    resultado: object, ticker: str
) -> ClassificacaoAtivo | None:
    """Interpreta o resultado do validador BDR/CVM.

    ``None`` ou valores inconclusivos indicam fallback heurístico. Valores
    explícitos de não-BDR impedem o heurístico.
    """
    if resultado is None:
        return None
    if isinstance(resultado, ClassificacaoAtivo):
        return resultado
    if isinstance(resultado, TipoAtivo):
        return _resultado_bdr_tipo(ticker, resultado)
    if isinstance(resultado, bool):
        return _resultado_bdr_bool(ticker, resultado)
    if isinstance(resultado, str):
        return _resultado_bdr_texto(ticker, resultado)
    if isinstance(resultado, Mapping):
        return _resultado_bdr_mapping(ticker, resultado)
    return _resultado_bdr_objeto(ticker, resultado)

def _resultado_bdr_tipo(
    ticker: str, tipo: TipoAtivo
) -> ClassificacaoAtivo | None:
    """Traduz um ``TipoAtivo`` retornado pelo validador BDR."""
    if tipo is TipoAtivo.BDR:
        return _classificacao_bdr_validada(ticker)
    if tipo is TipoAtivo.DESCONHECIDO:
        return None
    return _classificacao_bdr_nao(ticker)

def _resultado_bdr_bool(
    ticker: str, validado: bool
) -> ClassificacaoAtivo | None:
    """Traduz um booleano retornado pelo validador BDR."""
    if validado:
        return _classificacao_bdr_validada(ticker)
    return _classificacao_bdr_nao(ticker)

def _resultado_bdr_texto(
    ticker: str, texto: str
) -> ClassificacaoAtivo | None:
    """Traduz um status textual retornado pelo validador BDR."""
    normalizado = _texto_norm(texto)
    if normalizado in {
        "INCONCLUSIVO",
        "INDISPONIVEL",
        "SEM DADOS",
        "DESCONHECIDO",
        "UNKNOWN",
        "ERRO",
    }:
        return None
    if normalizado in {
        "NAO BDR",
        "NAO E BDR",
        "FALSE",
        "NAO",
        "INVALIDO",
        "DERIVATIVO",
    }:
        return _classificacao_bdr_nao(ticker)
    if "BDR" in normalizado or normalizado in {
        "VALIDADA",
        "VALIDADO",
        "CONFIRMADO",
        "DR2",
        "DR3",
        "DRE",
    }:
        return _classificacao_bdr_validada(ticker)
    return None

def _resultado_bdr_mapping(
    ticker: str, dados: Mapping[str, object]
) -> ClassificacaoAtivo | None:
    """Interpreta um mapping retornado pelo validador BDR."""
    for chave in ("validado", "eh_bdr", "is_bdr", "confirmado", "bdr"):
        if chave in dados:
            return _resultado_bdr_bool(ticker, bool(dados[chave]))
    if dados.get("inconclusivo") or not dados.get("encontrado", True):
        return None
    if dados.get("derivativo") or dados.get("nao_bdr"):
        return _classificacao_bdr_nao(ticker)
    return _resultado_bdr_primeiro_valor(
        ticker,
        dados,
        ("status", "resultado", "tipo", "tipo_bdr", "type_bdr", "typeBDR"),
    )


def _resultado_bdr_primeiro_valor(
    ticker: str,
    dados: Mapping[str, object],
    chaves: tuple[str, ...],
) -> ClassificacaoAtivo | None:
    """Interpreta o primeiro valor não nulo dentre as chaves do mapping."""
    for chave in chaves:
        valor = dados.get(chave)
        if valor is not None:
            return _resultado_bdr_valor(ticker, valor)
    return None


def _resultado_bdr_valor(
    ticker: str, valor: object
) -> ClassificacaoAtivo | None:
    """Retorna a classificação BDR de um valor booleano, de tipo ou textual."""
    if isinstance(valor, bool):
        return _resultado_bdr_bool(ticker, valor)
    if isinstance(valor, TipoAtivo):
        return _resultado_bdr_tipo(ticker, valor)
    return _resultado_bdr_texto(ticker, str(valor))

def _resultado_bdr_objeto(
    ticker: str, resultado: object
) -> ClassificacaoAtivo | None:
    """Interpreta um objeto retornado pelo validador BDR."""
    for atributo in ("validado", "eh_bdr", "is_bdr", "confirmado"):
        valor = getattr(resultado, atributo, None)
        if isinstance(valor, bool):
            return _resultado_bdr_bool(ticker, valor)
    if getattr(resultado, "inconclusivo", False):
        return None
    if getattr(resultado, "derivativo", False) or getattr(
        resultado, "nao_bdr", False
    ):
        return _classificacao_bdr_nao(ticker)
    for atributo in ("status", "resultado", "tipo_bdr", "type_bdr", "tipo"):
        valor = getattr(resultado, atributo, None)
        if isinstance(valor, bool):
            return _resultado_bdr_bool(ticker, valor)
        if isinstance(valor, TipoAtivo):
            return _resultado_bdr_tipo(ticker, valor)
        if valor is not None:
            return _resultado_bdr_texto(ticker, str(valor))
    return None

def _classificacao_bdr_validada(ticker: str) -> ClassificacaoAtivo:
    """Monta a classificação de BDR validado por B3/CVM."""
    return ClassificacaoAtivo(
        ticker=ticker,
        tipo=TipoAtivo.BDR,
        sub_tipo=None,
        fonte=FonteClassificacao.VALIDADA,
    )

def _classificacao_bdr_nao(ticker: str) -> ClassificacaoAtivo:
    """Monta a classificação de instrumento explicitamente não-BDR."""
    return ClassificacaoAtivo(
        ticker=ticker,
        tipo=TipoAtivo.DESCONHECIDO,
        sub_tipo=None,
        fonte=FonteClassificacao.NAO_CLASSIFICAVEL,
    )
