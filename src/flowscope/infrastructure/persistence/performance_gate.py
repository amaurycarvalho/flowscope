"""Adaptadores SQLite e gate de fonte ativa de Performance.

Os adaptadores preservam os contratos dos stores JSON (`ler`/`gravar` do
snapshot e `obter`/`registrar` do cache) e o gate seleciona o store legado
antes do cutover e somente SQLite depois, sem dual-write.
"""

from __future__ import annotations

from flowscope.application.performance.modelos import PerformanceCacheKey
from flowscope.domain.persistence import DOMINIO_PERFORMANCE
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)


class SQLitePerformanceSnapshotStore:
    """Store SQLite compatível com o snapshot legado de Performance."""

    def __init__(
        self: SQLitePerformanceSnapshotStore, repo: PerformanceRepository
    ) -> None:
        """Recebe o repositório SQLite de Performance."""
        self._repo = repo

    def ler(self: SQLitePerformanceSnapshotStore) -> dict | None:
        """Lê o snapshot corrente do SQLite."""
        return self._repo.ler_snapshot()

    def gravar(self: SQLitePerformanceSnapshotStore, snapshot: dict) -> bool:
        """Grava o snapshot corrente no SQLite."""
        return self._repo.gravar_snapshot(snapshot)


class SQLitePerformanceCache:
    """Cache SQLite compatível com o cache pré-calculado legado."""

    def __init__(
        self: SQLitePerformanceCache, repo: PerformanceRepository
    ) -> None:
        """Recebe o repositório SQLite de Performance."""
        self._repo = repo

    def obter(
        self: SQLitePerformanceCache, chave: PerformanceCacheKey
    ) -> dict | None:
        """Obtém o resultado do cache pela chave lógica."""
        return self._repo.obter_cache(chave)

    def registrar(
        self: SQLitePerformanceCache,
        chave: PerformanceCacheKey,
        resultado: dict,
    ) -> None:
        """Registra o resultado do benchmark na chave lógica."""
        self._repo.registrar_cache(chave, resultado)


class _GatedPerformanceBase:
    """Base de delegação gateada entre store legado e SQLite."""

    def __init__(
        self: _GatedPerformanceBase,
        *,
        gate: object,
        legacy: object,
        sqlite: object,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o adaptador SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def _ativo(self: _GatedPerformanceBase) -> object:
        """Seleciona a fonte ativa do domínio ``performance``."""
        if (
            self._gate.active_source(DOMINIO_PERFORMANCE)  # type: ignore[attr-defined]
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy

    def __getattr__(self: _GatedPerformanceBase, nome: str) -> object:
        """Encaminha atributos auxiliares para a fonte ativa."""
        if nome.startswith("_"):
            raise AttributeError(nome)
        return getattr(self._ativo(), nome)


class GatedPerformanceSnapshotStore(_GatedPerformanceBase):
    """Seleciona snapshot legado ou SQLite pela fonte ativa."""

    def ler(self: GatedPerformanceSnapshotStore) -> dict | None:
        """Lê o snapshot somente na fonte ativa."""
        return self._ativo().ler()  # type: ignore[attr-defined]

    def gravar(self: GatedPerformanceSnapshotStore, snapshot: dict) -> bool:
        """Grava o snapshot somente na fonte ativa."""
        return bool(self._ativo().gravar(snapshot))  # type: ignore[attr-defined]


class GatedPerformanceCache(_GatedPerformanceBase):
    """Seleciona cache legado ou SQLite pela fonte ativa."""

    def obter(
        self: GatedPerformanceCache, chave: PerformanceCacheKey
    ) -> dict | None:
        """Obtém o resultado somente na fonte ativa."""
        return self._ativo().obter(chave)  # type: ignore[attr-defined]

    def registrar(
        self: GatedPerformanceCache,
        chave: PerformanceCacheKey,
        resultado: dict,
    ) -> None:
        """Registra o resultado somente na fonte ativa."""
        self._ativo().registrar(chave, resultado)  # type: ignore[attr-defined]


__all__ = [
    "GatedPerformanceCache",
    "GatedPerformanceSnapshotStore",
    "SQLitePerformanceCache",
    "SQLitePerformanceSnapshotStore",
]
