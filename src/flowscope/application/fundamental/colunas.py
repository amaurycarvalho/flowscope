"""Seleção de colunas visíveis da tabela de Fundamentos.

As colunas fixas (Ticker e Nome) permanecem sempre visíveis. Para as demais,
o padrão oculta colunas cujo conteúdo seja ``N/A`` em todas as linhas exibidas,
podendo o usuário forçar a exibição ou o ocultamento de cada coluna.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from flowscope.application.fundamental.formatters import NA
from flowscope.application.fundamental.linhas import _COLUNAS

#: Identificadores das colunas sempre visíveis (identidade da linha).
COLUNAS_FIXAS = tuple(coluna_id for coluna_id, _ in _COLUNAS[:2])

#: Pares ``(id, rótulo)`` das colunas que podem ser exibidas ou ocultadas.
COLUNAS_SELECIONAVEIS = tuple(
    (coluna_id, rotulo)
    for coluna_id, rotulo in _COLUNAS
    if coluna_id not in COLUNAS_FIXAS
)

_IDS_SELECIONAVEIS = tuple(coluna_id for coluna_id, _ in COLUNAS_SELECIONAVEIS)
_INDICE_POR_COLUNA = {
    coluna_id: indice for indice, (coluna_id, _) in enumerate(_COLUNAS)
}


@dataclass(frozen=True)
class PreferenciaColunasFundamental:
    """Ajustes explícitos do usuário sobre o padrão automático de colunas."""

    forcadas_visiveis: frozenset[str] = frozenset()
    forcadas_ocultas: frozenset[str] = frozenset()

    def __post_init__(self: "PreferenciaColunasFundamental") -> None:
        """Normaliza os conjuntos limitando-os às colunas selecionáveis."""
        validas = frozenset(_IDS_SELECIONAVEIS)
        visiveis = frozenset(self.forcadas_visiveis) & validas
        ocultas = (frozenset(self.forcadas_ocultas) & validas) - visiveis
        object.__setattr__(self, "forcadas_visiveis", visiveis)
        object.__setattr__(self, "forcadas_ocultas", ocultas)


def colunas_com_conteudo(
    linhas: Sequence[Sequence[str]],
) -> frozenset[str]:
    """Retorna as colunas selecionáveis com ao menos uma célula diferente de N/A.

    Sem linhas, considera todas as colunas com conteúdo para não ocultar a
    tabela antes da carga de dados.
    """
    if not linhas:
        return frozenset(_IDS_SELECIONAVEIS)
    visiveis: list[str] = []
    for coluna_id in _IDS_SELECIONAVEIS:
        indice = _INDICE_POR_COLUNA[coluna_id]
        if any(
            indice < len(linha) and str(linha[indice]) != NA for linha in linhas
        ):
            visiveis.append(coluna_id)
    return frozenset(visiveis)


def colunas_efetivas(
    preferencia: PreferenciaColunasFundamental,
    linhas: Sequence[Sequence[str]],
) -> frozenset[str]:
    """Resolve as colunas visíveis aplicando padrão, overrides e colunas fixas."""
    conteudo = colunas_com_conteudo(linhas)
    visiveis = set(COLUNAS_FIXAS)
    for coluna_id in _IDS_SELECIONAVEIS:
        if coluna_id in preferencia.forcadas_visiveis or (
            coluna_id not in preferencia.forcadas_ocultas
            and coluna_id in conteudo
        ):
            visiveis.add(coluna_id)
    return frozenset(visiveis)


def preferencia_de_selecao(
    selecionadas: Iterable[str],
    linhas: Sequence[Sequence[str]],
) -> PreferenciaColunasFundamental:
    """Constrói overrides relativos ao padrão a partir da seleção do diálogo."""
    escolhidas = frozenset(selecionadas) & frozenset(_IDS_SELECIONAVEIS)
    conteudo = colunas_com_conteudo(linhas)
    forcadas_visiveis = {
        coluna_id
        for coluna_id in escolhidas
        if coluna_id not in conteudo
    }
    forcadas_ocultas = {
        coluna_id
        for coluna_id in _IDS_SELECIONAVEIS
        if coluna_id in conteudo and coluna_id not in escolhidas
    }
    return PreferenciaColunasFundamental(
        frozenset(forcadas_visiveis), frozenset(forcadas_ocultas)
    )
