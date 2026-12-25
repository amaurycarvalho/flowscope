"""Adaptadores e gate de fonte ativa dos metadados de frescor dos caches."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from flowscope.domain.persistence import DOMINIO_CACHE_METADADOS
from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)


class LegacyCacheMetadataStore:
    """Store JSON legado dos metadados de frescor (pré-cutover)."""

    def __init__(
        self: LegacyCacheMetadataStore, cache_dir: Path | str
    ) -> None:
        """Recebe o diretório de cache legado."""
        self._cache_dir = Path(cache_dir)

    def _path(self: LegacyCacheMetadataStore, key: str) -> Path:
        """Resolve o caminho do arquivo de metadados da chave."""
        return self._cache_dir / f"{key}.json"

    def read_meta(
        self: LegacyCacheMetadataStore, key: str
    ) -> dict[str, object] | None:
        """Lê o metadado legado, ou ``None`` quando ausente/corrompido."""
        caminho = self._path(key)
        if not caminho.exists():
            return None
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        return dados if isinstance(dados, dict) else None

    def write_meta(
        self: LegacyCacheMetadataStore,
        key: str,
        payload: Mapping[str, object],
    ) -> None:
        """Grava o metadado legado de forma atômica."""
        _atomic_write_bytes(
            self._path(key),
            json.dumps(
                dict(payload), ensure_ascii=False, default=str
            ).encode("utf-8"),
        )

    def invalidate(self: LegacyCacheMetadataStore, key: str) -> None:
        """Remove o metadado legado."""
        caminho = self._path(key)
        if caminho.exists():
            caminho.unlink()


class GatedCacheMetadataStore:
    """Seleciona metadado JSON legado ou SQLite pela fonte ativa."""

    def __init__(
        self: GatedCacheMetadataStore,
        *,
        gate: object,
        legacy: object,
        sqlite: object,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def _ativo(self: GatedCacheMetadataStore) -> object:
        """Seleciona a fonte ativa do domínio ``cache_metadados``."""
        if (
            self._gate.active_source(DOMINIO_CACHE_METADADOS)  # type: ignore[attr-defined]
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy

    def read_meta(
        self: GatedCacheMetadataStore, key: str
    ) -> dict[str, object] | None:
        """Lê o metadado somente da fonte ativa."""
        return self._ativo().read_meta(key)  # type: ignore[attr-defined]

    def write_meta(
        self: GatedCacheMetadataStore,
        key: str,
        payload: Mapping[str, object],
    ) -> None:
        """Grava o metadado somente na fonte ativa."""
        self._ativo().write_meta(key, payload)  # type: ignore[attr-defined]

    def invalidate(self: GatedCacheMetadataStore, key: str) -> None:
        """Invalida o metadado somente na fonte ativa."""
        self._ativo().invalidate(key)  # type: ignore[attr-defined]


__all__ = [
    "CacheEstadoRepository",
    "GatedCacheMetadataStore",
    "LegacyCacheMetadataStore",
]
