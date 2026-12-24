"""Testes da porta de persistência do mapa mental com fake em memória."""

from pathlib import Path

from flowscope.application.mapa_mental import MindMapStore
from flowscope.domain.mapa_mental import MapaMental


class _FakeStore:
    def __init__(self) -> None:
        self._mapas: dict[str, MapaMental] = {}

    def obter(self, ticker: str) -> MapaMental | None:
        return self._mapas.get(ticker)

    def salvar(self, mapa: MapaMental) -> None:
        self._mapas[mapa.ticker] = mapa

    def tickers(self) -> list[str]:
        return sorted(self._mapas)

    def paths(self) -> list[Path]:
        return [Path(f"{t}.json") for t in self.tickers()]

    def caminho(self, ticker: str) -> Path:
        return Path(f"{ticker}.json")

    def tokens_estado(self) -> list[tuple[str, str]]:
        return [(ticker, ticker) for ticker in self.tickers()]


def test_fake_satisfaz_a_porta() -> None:
    store: MindMapStore = _FakeStore()
    mapa = MapaMental(ticker="PETR4")
    store.salvar(mapa)
    assert store.obter("PETR4") == mapa
    assert store.tickers() == ["PETR4"]
    assert isinstance(store, MindMapStore)
