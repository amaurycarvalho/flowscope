"""Read-model de grade, evolução e mapa mental sobre resultados persistidos.

As funções deste módulo apenas leem resultados/persistidos já gravados, sem
validar fingerprint, executar motores ou recalcular regras na renderização.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date


def ler_resultado_persistido(
    store: object | None,
    ticker: str,
    data_referencia: date | None = None,
) -> object | None:
    """Lê a avaliação persistida mais recente do ticker, sem recalcular."""
    if store is None:
        return None
    obter = getattr(store, "obter", None)
    if not callable(obter):
        return None
    return obter(ticker, data_referencia)


def ler_historico_persistido(
    store: object | None, ticker: str
) -> list[object]:
    """Lê o histórico persistido do ticker, sem recalcular nem validar cache."""
    if store is None:
        return []
    historico = getattr(store, "historico", None)
    if not callable(historico):
        return []
    return list(historico(ticker) or [])


def listar_resultados_persistidos(
    store: object | None,
    tickers: Iterable[str],
    data_referencia: date | None = None,
) -> dict[str, object]:
    """Monta o mapa ticker→resultado corrente apenas por leitura persistida."""
    resultado: dict[str, object] = {}
    for ticker in tickers:
        avaliacao = ler_resultado_persistido(store, ticker, data_referencia)
        if avaliacao is not None:
            resultado[ticker] = avaliacao
    return resultado


def ler_resultado_de_metodo(
    store: object | None,
    metodo: str,
    *args: object,
) -> object | None:
    """Chama somente um método de leitura tolerante do store informado."""
    if store is None:
        return None
    funcao = getattr(store, metodo, None)
    if not callable(funcao):
        return None
    return funcao(*args)


class ReadModelEvolucao:
    """Leitura persistida de datas e observações para o painel de evolução."""

    def __init__(self: ReadModelEvolucao, store: object | None) -> None:
        """Recebe o store histórico persistido."""
        self._store = store

    def datas(self: ReadModelEvolucao, ticker: str) -> list[date]:
        """Retorna as datas persistidas, sem cálculo nem validação de cache."""
        if self._store is None:
            return []
        datas = getattr(self._store, "datas", None)
        if not callable(datas):
            return []
        return list(datas(ticker) or [])

    def observacoes(
        self: ReadModelEvolucao,
        ticker: str,
        inicio: date,
        fim: date,
    ) -> list[object]:
        """Retorna as observações persistidas do intervalo, sem recalcular."""
        if self._store is None:
            return []
        historico = getattr(self._store, "historico", None)
        if not callable(historico):
            return []
        return list(historico(ticker, inicio, fim) or [])


def resultados_por_ticker(
    store: object | None,
    tickers: Sequence[str],
) -> dict[str, object]:
    """Atalho de leitura para grade/tabela a partir do store de avaliações."""
    return listar_resultados_persistidos(store, tickers)


__all__ = [
    "ReadModelEvolucao",
    "ler_historico_persistido",
    "ler_resultado_de_metodo",
    "ler_resultado_persistido",
    "listar_resultados_persistidos",
    "resultados_por_ticker",
]
