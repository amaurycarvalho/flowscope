"""Interpretação de resultados CVM para classificação determinística de fundos."""

import re
import unicodedata
from collections.abc import Callable, Mapping

from flowscope.domain.fii.classification import (
    ClassificacaoAtivo,
    FonteClassificacao,
    SubTipoAcao,
    SubTipoFii,
    TipoAtivo,
)


def classificar_fundo_cvm(
    ticker: str, resolvers: Mapping[str, object]
) -> "ClassificacaoAtivo | None":
    """Resolve a classificação do fundo pela identidade B3 e registro CVM."""
    combinado = resolvers.get("fundo_cvm")
    if callable(combinado):
        resultado = _chamar_resolver(combinado, ticker)
        interpretado = _interpretar_classificacao_fundo(resultado, ticker)
        if interpretado is not None:
            return interpretado
    resolver_cnpj = resolvers.get("cnpj")
    resolver_cvm = resolvers.get("cvm")
    if not callable(resolver_cvm):
        return None
    if callable(resolver_cnpj):
        cnpj = _chamar_resolver(resolver_cnpj, ticker)
        if not isinstance(cnpj, str) or not cnpj.strip():
            return None
        normalizado = re.sub(r"\D", "", cnpj)
        return _interpretar_classificacao_fundo(
            _chamar_resolver(resolver_cvm, normalizado), ticker
        )
    return _interpretar_classificacao_fundo(
        _chamar_resolver(resolver_cvm, ticker), ticker
    )

def _chamar_resolver(resolver: Callable[[str], object], argumento: str) -> object:
    """Executa um resolver de classificação, tolerando falhas."""
    try:
        return resolver(argumento)
    except Exception:  # fallback tolerante: segue fluxo anterior
        return None

def _texto_norm(valor: object) -> str:
    """Normaliza um texto de classificação sem acentos e em maiúsculas."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", str(valor or ""))
        if unicodedata.category(caractere) != "Mn"
    )
    return re.sub(r"[\s_-]+", " ", sem_acento).strip().upper()

def _tipo_de_texto(valor: object) -> TipoAtivo | None:
    """Retorna o ``TipoAtivo`` correspondente a um tipo textual."""
    texto = _texto_norm(valor)
    if not texto:
        return None
    if texto in {"FIIM", "ETF"} or texto.startswith("ETF "):
        return TipoAtivo.ETF
    if texto == "FII" or (texto.startswith("FII") and "IMOB" in texto):
        return TipoAtivo.FII
    if texto == "BDR":
        return TipoAtivo.BDR
    if texto in {"ACAO", "ACOES"}:
        return TipoAtivo.ACAO
    return None

def _interpretar_classificacao_fundo(
    resultado: object, ticker: str
) -> ClassificacaoAtivo | None:
    """Normaliza o retorno do resolver de fundo em classificação determinística."""
    if resultado is None or resultado is False:
        return None
    if isinstance(resultado, ClassificacaoAtivo):
        return resultado
    if isinstance(resultado, TipoAtivo):
        tipo = resultado
        fonte = FonteClassificacao.CVM
    elif isinstance(resultado, str):
        tipo = _tipo_de_texto(resultado)
        fonte = FonteClassificacao.CVM
    elif isinstance(resultado, Mapping):
        return _classificacao_fundo_de_mapping(resultado, ticker)
    else:
        tipo = _tipo_objeto(resultado)
        fonte = _fonte_objeto(resultado)
    if tipo is None:
        return None
    return _classificacao_de_tipo(ticker, tipo, fonte)

def _classificacao_fundo_de_mapping(
    dados: Mapping[str, object], ticker: str
) -> ClassificacaoAtivo | None:
    """Interpreta um mapping retornado pelo resolver de fundo."""
    ativo = dados.get("ativo")
    if ativo is False:
        return None
    tipo = _tipo_de_texto(
        dados.get("tipo_classe")
        or dados.get("tipo")
        or dados.get("classificacao")
    )
    if tipo is None:
        return None
    return _classificacao_de_tipo(ticker, tipo, FonteClassificacao.CVM)

def _tipo_objeto(resultado: object) -> TipoAtivo | None:
    """Extrai o ``TipoAtivo`` de um objeto de classificação de fundo."""
    for atributo in ("tipo_classe", "tipo", "classificacao"):
        valor = getattr(resultado, atributo, None)
        if isinstance(valor, TipoAtivo):
            return valor
        if valor is not None:
            tipo = _tipo_de_texto(valor)
            if tipo is not None:
                return tipo
    return None

def _fonte_objeto(resultado: object) -> FonteClassificacao:
    """Extrai a fonte de um objeto de classificação, com fallback CVM."""
    fonte = getattr(resultado, "fonte", None)
    return fonte if isinstance(fonte, FonteClassificacao) else FonteClassificacao.CVM

def _classificacao_de_tipo(
    ticker: str, tipo: TipoAtivo, fonte: FonteClassificacao
) -> ClassificacaoAtivo:
    """Monta a classificação de um fundo a partir do tipo resolvido."""
    sub_tipo: SubTipoAcao | SubTipoFii | None = None
    if tipo is TipoAtivo.ETF:
        sub_tipo = SubTipoAcao.ETF
    return ClassificacaoAtivo(
        ticker=ticker,
        tipo=tipo,
        sub_tipo=sub_tipo,
        fonte=fonte,
    )
