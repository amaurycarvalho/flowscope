"""Portas da aplicação para o mapa mental de um ticker."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from flowscope.domain.mapa_mental import MapaMental


@runtime_checkable
class MindMapStore(Protocol):
    """Persistência cacheada do mapa mental por ticker."""

    def obter(self: MindMapStore, ticker: str) -> MapaMental | None:
        """Retorna o mapa em cache do ticker, ou ``None`` se ausente/inválido."""
        ...

    def salvar(self: MindMapStore, mapa: MapaMental) -> None:
        """Grava o mapa de forma atômica."""
        ...

    def tickers(self: MindMapStore) -> list[str]:
        """Lista os tickers com mapa válido em cache."""
        ...

    def paths(self: MindMapStore) -> list[Path]:
        """Lista os caminhos dos arquivos de cache do mapa."""
        ...

    def caminho(self: MindMapStore, ticker: str) -> Path:
        """Retorna o caminho do arquivo de cache de um ticker."""
        ...

    def tokens_estado(self: MindMapStore) -> list[tuple[str, str]]:
        """Retorna tokens determinísticos de estado dos mapas da fonte ativa."""
        ...
