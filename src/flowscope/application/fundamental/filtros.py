"""Modelo, validação e aplicação do filtro global de Fundamentos.

As regras comparam o texto exibido nas 34 colunas da tabela fundamentalista.
A combinação é sequencial de cima para baixo, sem precedência booleana.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from flowscope.application.fundamental.filtros_operadores import (
    CONECTOR_E,
    CONECTOR_OU,
    CONECTORES,
    OP_CONTEM_LISTA,
    OP_CONTEM_TEXTO,
    OP_DIFERENTE,
    OP_IGUAL,
    OP_INICIA_COM_TEXTO,
    OP_MAIOR,
    OP_MAIOR_IGUAL,
    OP_MENOR,
    OP_MENOR_IGUAL,
    OP_NAO_CONTEM_LISTA,
    OP_NAO_CONTEM_TEXTO,
    OP_NAO_INICIA_COM_TEXTO,
    OP_REGEX,
    OPERADORES,
    avaliar_operador,
    interpretar_numero,
    limpar_texto,
)
from flowscope.application.fundamental.linhas import _COLUNAS, montar_linhas

__all__ = [
    "COLUNAS_FILTRO",
    "CONECTORES",
    "CONECTOR_E",
    "CONECTOR_OU",
    "OPERADORES",
    "OP_CONTEM_LISTA",
    "OP_CONTEM_TEXTO",
    "OP_DIFERENTE",
    "OP_IGUAL",
    "OP_INICIA_COM_TEXTO",
    "OP_MAIOR",
    "OP_MAIOR_IGUAL",
    "OP_MENOR",
    "OP_MENOR_IGUAL",
    "OP_NAO_CONTEM_LISTA",
    "OP_NAO_CONTEM_TEXTO",
    "OP_NAO_INICIA_COM_TEXTO",
    "OP_REGEX",
    "FiltroFundamental",
    "RegraFiltro",
    "avaliar_operador",
    "avaliar_regra",
    "filtrar_dados",
    "filtrar_linhas",
    "interpretar_numero",
    "linha_satisfaz_filtro",
    "normalizar_coluna",
    "normalizar_conector",
    "tickers_ativos",
    "validar_filtro",
    "validar_regra",
]

COLUNAS_FILTRO = tuple(rotulo for _coluna, rotulo in _COLUNAS)

_POR_COLUNA: dict[str, str] = {}
_INDICE_POR_COLUNA: dict[str, int] = {}
for _indice, (_id, _rotulo) in enumerate(_COLUNAS):
    _POR_COLUNA[_id.casefold()] = _id
    _POR_COLUNA[_rotulo.casefold()] = _id
    _INDICE_POR_COLUNA[_id] = _indice
    _INDICE_POR_COLUNA[_rotulo] = _indice


@dataclass(frozen=True)
class RegraFiltro:
    """Uma regra sobre uma coluna exibida de Fundamentos."""

    coluna: str
    operador: str
    valor: str
    conector: str = CONECTOR_E


@dataclass(frozen=True)
class FiltroFundamental:
    """Conjunto ordenado de regras de filtro; vazio remove o filtro."""

    regras: tuple[RegraFiltro, ...] = ()

    def __post_init__(self: "FiltroFundamental") -> None:
        """Normaliza a sequência recebida para uma tupla imutável."""
        object.__setattr__(self, "regras", tuple(self.regras or ()))

    @property
    def vazio(self: "FiltroFundamental") -> bool:
        """Indica que o filtro não possui regras ativas."""
        return not self.regras


def normalizar_coluna(coluna: object) -> str | None:
    """Resolve um id ou rótulo de coluna para o id canônico."""
    chave = limpar_texto(coluna).casefold()
    return _POR_COLUNA.get(chave)


def normalizar_conector(conector: object, primeira: bool = False) -> str:
    """Resolve o conector; a primeira regra sempre usa ``E``."""
    if primeira:
        return CONECTOR_E
    texto = limpar_texto(conector).upper()
    return texto if texto in CONECTORES else CONECTOR_E


def validar_regra(regra: RegraFiltro, indice: int = 0) -> list[str]:
    """Retorna as mensagens de validação de uma regra."""
    erros: list[str] = []
    prefixo = f"Regra {indice + 1}: "
    erros.extend(prefixo + item for item in _erros_regra(regra))
    if indice > 0 and limpar_texto(regra.conector).upper() not in CONECTORES:
        erros.append(prefixo + "conector inválido.")
    return erros


def _erros_regra(regra: RegraFiltro) -> list[str]:
    """Valida coluna, operador, valor e expressão regular da regra."""
    erros = _erros_coluna_operador(regra)
    valor = limpar_texto(regra.valor)
    if not valor:
        erros.append("informe um valor.")
        return erros
    if limpar_texto(regra.operador) == OP_REGEX:
        erros.extend(_erros_regex(valor))
    return erros


def _erros_coluna_operador(regra: RegraFiltro) -> list[str]:
    """Valida a coluna e o operador selecionados."""
    erros: list[str] = []
    if not limpar_texto(regra.coluna):
        erros.append("selecione uma coluna.")
    elif normalizar_coluna(regra.coluna) is None:
        erros.append("coluna inválida.")
    operador = limpar_texto(regra.operador)
    if not operador:
        erros.append("selecione um operador.")
    elif operador not in OPERADORES:
        erros.append("operador inválido.")
    return erros


def _erros_regex(valor: str) -> list[str]:
    """Valida a sintaxe de uma expressão regular."""
    import re

    try:
        re.compile(valor)
    except re.error:
        return ["expressão regular inválida."]
    return []


def validar_filtro(filtro: FiltroFundamental | None) -> list[str]:
    """Retorna todas as mensagens de validação do filtro."""
    if filtro is None:
        return []
    erros: list[str] = []
    for indice, regra in enumerate(filtro.regras):
        erros.extend(validar_regra(regra, indice))
    return erros


def avaliar_regra(regra: RegraFiltro, linha: Sequence[str]) -> bool:
    """Avalia uma regra contra os textos exibidos de uma linha."""
    coluna = normalizar_coluna(regra.coluna)
    if coluna is None:
        return False
    indice = _INDICE_POR_COLUNA.get(coluna)
    if indice is None or indice >= len(linha):
        return False
    return avaliar_operador(
        linha[indice], limpar_texto(regra.operador), limpar_texto(regra.valor)
    )


def linha_satisfaz_filtro(
    linha: Sequence[str], filtro: FiltroFundamental | None
) -> bool:
    """Aplica as regras sequencialmente, sem precedência booleana."""
    if filtro is None or not filtro.regras:
        return True
    acumulado = avaliar_regra(filtro.regras[0], linha)
    for regra in filtro.regras[1:]:
        resultado = avaliar_regra(regra, linha)
        if limpar_texto(regra.conector).upper() == CONECTOR_OU:
            acumulado = acumulado or resultado
        else:
            acumulado = acumulado and resultado
    return acumulado


def filtrar_linhas(
    linhas: Sequence[Sequence[str]], filtro: FiltroFundamental | None
) -> list[tuple[str, ...]]:
    """Filtra linhas preservando ordem e sem alterar as originais."""
    return [
        tuple(linha)
        for linha in linhas
        if linha_satisfaz_filtro(linha, filtro)
    ]


def filtrar_dados(
    dados: Mapping[str, object], filtro: FiltroFundamental | None
) -> dict[str, object]:
    """Filtra os dados por ticker, preservando a ordem e sem mutação."""
    if filtro is None or not filtro.regras:
        return dict(dados)
    linhas = filtrar_linhas(montar_linhas(dados), filtro)
    tickers = {linha[0] for linha in linhas if linha}
    return {ticker: dados[ticker] for ticker in dados if ticker in tickers}


def tickers_ativos(
    dados: Mapping[str, object],
    watchlist: Sequence[str],
    filtro: FiltroFundamental | None,
) -> list[str]:
    """Retorna os tickers da watchlist ativos segundo o filtro."""
    if filtro is None or not filtro.regras:
        return list(watchlist)
    linhas = {linha[0]: linha for linha in montar_linhas(dados) if linha}
    return [
        ticker
        for ticker in watchlist
        if ticker in linhas and linha_satisfaz_filtro(linhas[ticker], filtro)
    ]
