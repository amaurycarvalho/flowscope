"""Filtragem pura do payload de performance pelos tickers ativos."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from flowscope.application.performance.classificacao import (
    benchmark_padrao,
    benchmarks_disponiveis,
)


def filtrar_payload(
    payload: Mapping[str, object] | None,
    tickers_ativos: Sequence[str],
) -> dict:
    """Restringe o payload aos tickers ativos e recalcula benchmarks."""
    origem = payload if isinstance(payload, Mapping) else {}
    ativos = _ativos_ordenados(tickers_ativos)
    conjunto = set(ativos)
    tipos = _filtrar_tipos(origem.get("ticker_types"), conjunto)
    benchmarks = benchmarks_disponiveis(tipos)
    default = benchmark_padrao([t for t in ativos if t in tipos], tipos)
    resultados = _filtrar_resultados(
        origem.get("results"), benchmarks, conjunto
    )
    novo = dict(origem)
    novo.update(
        {
            "benchmarks": benchmarks,
            "default": default,
            "ticker_types": tipos,
            "results": resultados,
        }
    )
    return novo


def _ativos_ordenados(tickers: Sequence[str]) -> list[str]:
    """Normaliza a sequência de ativos preservando a ordem recebida."""
    return [str(ticker) for ticker in tickers if str(ticker)]


def _filtrar_tipos(
    tipos: object, ativos: set[str]
) -> dict[str, str]:
    """Filtra o mapa de tipos pelos ativos, preservando a ordem."""
    if not isinstance(tipos, Mapping):
        return {}
    return {
        str(ticker): str(tipo)
        for ticker, tipo in tipos.items()
        if str(ticker) in ativos
    }


def _filtrar_resultados(
    resultados: object,
    benchmarks: Sequence[str],
    ativos: set[str],
) -> dict[str, dict]:
    """Restringe os resultados aos benchmarks e tickers ativos."""
    if not isinstance(resultados, Mapping):
        return {}
    permitidos = set(benchmarks)
    filtrados: dict[str, dict] = {}
    for benchmark, resultado in resultados.items():
        if benchmark not in permitidos or not isinstance(resultado, Mapping):
            continue
        filtrados[str(benchmark)] = _filtrar_resultado(resultado, ativos)
    return filtrados


def _filtrar_resultado(
    resultado: Mapping[str, object], ativos: set[str]
) -> dict:
    """Copia o resultado e filtra a lista de tickers pelos ativos."""
    copia = dict(resultado)
    tickers = resultado.get("tickers")
    if isinstance(tickers, list):
        copia["tickers"] = [
            item
            for item in tickers
            if isinstance(item, Mapping) and str(item.get("ticker")) in ativos
        ]
    return copia


filtrar_payload_por_tickers = filtrar_payload
