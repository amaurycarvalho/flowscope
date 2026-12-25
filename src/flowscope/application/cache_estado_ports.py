"""Porta dos metadados de frescor dos caches condicionais."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol


class CacheEstadoPort(Protocol):
    """Contrato de leitura e gravação de metadados de frescor."""

    def read_meta(
        self: CacheEstadoPort, key: str
    ) -> dict[str, object] | None:
        """Lê o metadado da chave, ou ``None`` quando ausente/corrompido."""
        ...

    def write_meta(
        self: CacheEstadoPort, key: str, payload: Mapping[str, object]
    ) -> None:
        """Grava o metadado da chave de forma atômica."""
        ...

    def invalidate(self: CacheEstadoPort, key: str) -> None:
        """Remove o metadado da chave."""
        ...


__all__ = ["CacheEstadoPort"]
