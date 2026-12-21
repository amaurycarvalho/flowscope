"""Ordenação pura das linhas exibidas na tabela fundamentalista.

Define o tipo de chave de cada coluna exibida e produz a ordem dos tickers
para ordenação crescente ou decrescente, estável em empates e com células
ausentes (``N/A``) sempre ao final.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime

from flowscope.application.fundamental.filtros_numericos import interpretar_numero
from flowscope.application.fundamental.formatters import NA
from flowscope.application.fundamental.linhas import _COLUNAS

_COLUNAS_NUMERICAS = frozenset(
    {
        "p",
        "preco_tipico",
        "p_pt",
        "vp",
        "p_vp",
        "p_l",
        "dividend_yield",
        "ultimo_dividendo",
        "dividendo_anterior",
        "shorts_pct",
        "sir",
        "ffo_receita_12m",
        "ffo_receita_3m",
        "dividendos_receita_12m",
        "dividendos_receita_3m",
        "dividendos_ffo_12m",
        "dividendos_ffo_3m",
        "cotas",
        "cotistas",
        "patrimonio",
    }
)

_COLUNAS_DATA = frozenset({"ultima_data_com", "data_referencia"})

#: Ordem semântica das tendências, da mais fraca à mais forte.
_ORDEM_TENDENCIA = {
    "Forte Queda": 0,
    "Leve Queda": 1,
    "Estável": 2,
    "Leve Alta": 3,
    "Forte Alta": 4,
}

#: Ordem semântica das classes de tamanho, da menor à maior.
_ORDEM_CLASSE = {
    "Micro": 0,
    "Muito pequeno": 1,
    "Pequeno": 2,
    "Médio": 3,
    "Grande": 4,
    "Muito grande": 5,
    "Gigante": 6,
}

#: Ordem semântica das classificações de short, da menor à maior.
_ORDEM_SHORTS = {
    "Inexistente": 0,
    "Muito Baixo": 1,
    "Baixo": 2,
    "Alto": 3,
    "Muito Alto": 4,
}

#: Ordem semântica crescente das recomendações ordenáveis.
_ORDEM_RECOMENDACAO = {
    "Evitar": 0,
    "Aguardar preço": 1,
    "Oportunidade": 2,
    "Excelente oportunidade": 3,
}

#: Ordem crescente da confiança exibida para desempate.
_ORDEM_CONFIANCA = {
    "insuficiente": 0,
    "baixa": 1,
    "media": 2,
    "média": 2,
    "alta": 3,
}

#: Colunas de recomendação com grupo não ordenável ao final.
_COLUNAS_RECOMENDACAO = frozenset({"graham", "buffett"})

_ORDENAIS: Mapping[str, Mapping[str, int]] = {
    "tendencia_dividendo": _ORDEM_TENDENCIA,
    "ffo_trend": _ORDEM_TENDENCIA,
    "volume_shorts": _ORDEM_SHORTS,
    "risco_fechamento": _ORDEM_SHORTS,
    "classe_cotistas": _ORDEM_CLASSE,
    "classe_patrimonio": _ORDEM_CLASSE,
}

_INDICES = {
    coluna_id: posicao for posicao, (coluna_id, _cabecalho) in enumerate(_COLUNAS)
}


def _eh_ausente(valor: object) -> bool:
    """Indica se a célula representa ausência de dado (``N/A``)."""
    if valor is None:
        return True
    return str(valor).strip().casefold() == NA.casefold()


def _chave_numerica(valor: object) -> tuple[int, object]:
    """Retorna a chave numérica, com fallback textual se não interpretável."""
    numero = interpretar_numero(valor)
    if numero is not None:
        return (0, numero)
    return (1, str(valor).strip().casefold())


def _chave_data(valor: object) -> tuple[int, object]:
    """Retorna a chave cronológica de uma data ``DD/MM/AAAA``."""
    texto = str(valor).strip()
    try:
        return (0, datetime.strptime(texto, "%d/%m/%Y").date())
    except ValueError:
        return (1, texto.casefold())


def _chave_ordinal(
    valor: object, ordem: Mapping[str, int]
) -> tuple[int, object]:
    """Retorna a chave ordinal pelo rótulo, com fallback textual."""
    texto = str(valor).strip()
    if texto in ordem:
        return (0, ordem[texto])
    return (1, texto.casefold())


def chave_ordenacao(
    coluna_id: str, valor: object
) -> tuple[int, object] | None:
    """Retorna a chave de ordenação de uma célula, ou ``None`` se ausente."""
    if coluna_id in _COLUNAS_RECOMENDACAO:
        return _chave_recomendacao(valor)
    if _eh_ausente(valor):
        return None
    if coluna_id in _COLUNAS_NUMERICAS:
        return _chave_numerica(valor)
    if coluna_id in _COLUNAS_DATA:
        return _chave_data(valor)
    ordem = _ORDENAIS.get(coluna_id)
    if ordem is not None:
        return _chave_ordinal(valor, ordem)
    return (0, str(valor).strip().casefold())


def _prefixo_recomendacao(texto: str) -> str:
    """Extrai o prefixo da recomendação antes de `` · ``."""
    return texto.split(" · ", 1)[0].strip()


def _rank_confianca(resto: str) -> int:
    """Retorna a ordem da confiança exibida, com padrão baixo se ausente."""
    texto = resto.strip().casefold()
    if texto.startswith("confiança "):
        rotulo = texto.split("confiança ", 1)[1].strip()
        return _ORDEM_CONFIANCA.get(rotulo, 0)
    return 0


def _chave_recomendacao(valor: object) -> tuple[int, object] | None:
    """Retorna a chave semântica de recomendação, ou ``None`` se não ordenável."""
    texto = str(valor).strip()
    prefixo = _prefixo_recomendacao(texto)
    if prefixo in _ORDEM_RECOMENDACAO:
        resto = texto[len(prefixo):]
        rank = _ORDEM_RECOMENDACAO[prefixo]
        confianca = _rank_confianca(resto.lstrip(" ·"))
        return (0, (rank, confianca))
    if prefixo == "Inconclusivo" or _eh_ausente(texto):
        return None
    return (1, texto.casefold())


def _ordenar_recomendacoes(
    linhas: Sequence[tuple[str, ...]],
    coluna_id: str,
    *,
    decrescente: bool,
) -> list[str]:
    """Ordena recomendações com ``Inconclusivo`` e ``N/A`` fixos ao final."""
    indice = _INDICES[coluna_id]
    ordenaveis: list[tuple[tuple[int, object], str]] = []
    inconclusivos: list[str] = []
    ausentes: list[str] = []
    for linha in linhas:
        ticker = linha[0]
        valor = linha[indice] if indice < len(linha) else NA
        texto = str(valor).strip()
        if _prefixo_recomendacao(texto) == "Inconclusivo":
            inconclusivos.append(ticker)
            continue
        if _eh_ausente(texto):
            ausentes.append(ticker)
            continue
        chave = _chave_recomendacao(texto)
        if chave is None:
            inconclusivos.append(ticker)
        else:
            ordenaveis.append((chave, ticker))
    ordenaveis.sort(key=lambda item: item[0], reverse=decrescente)
    return (
        [ticker for _chave, ticker in ordenaveis]
        + inconclusivos
        + ausentes
    )


def ordenar_tickers(
    linhas: Sequence[tuple[str, ...]],
    coluna_id: str,
    *,
    decrescente: bool = False,
) -> list[str]:
    """Retorna os tickers em ordem estável pela coluna, sem mutar as linhas.

    Células ``N/A`` permanecem ao final tanto em ordem crescente quanto em
    ordem decrescente.
    """
    if coluna_id in _COLUNAS_RECOMENDACAO:
        return _ordenar_recomendacoes(
            linhas, coluna_id, decrescente=decrescente
        )
    indice = _INDICES[coluna_id]
    presentes: list[tuple[tuple[int, object], str]] = []
    ausentes: list[str] = []
    for linha in linhas:
        ticker = linha[0]
        valor = linha[indice] if indice < len(linha) else NA
        chave = chave_ordenacao(coluna_id, valor)
        if chave is None:
            ausentes.append(ticker)
        else:
            presentes.append((chave, ticker))
    presentes.sort(key=lambda item: item[0], reverse=decrescente)
    return [ticker for _chave, ticker in presentes] + ausentes
