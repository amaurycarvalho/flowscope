"""Caso de uso explícito de migração/cutover dos metadados de cache."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_CACHE_METADADOS

CacheMetadataMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoCacheMetadados = RelatorioMigracaoDominio


class MigrarCacheMetadadosUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita dos metadados de frescor."""

    def __init__(
        self: MigrarCacheMetadadosUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração dos metadados."""
        super().__init__(gateway, DOMINIO_CACHE_METADADOS)


__all__ = [
    "CacheMetadataMigrationGateway",
    "MigrarCacheMetadadosUseCase",
    "RelatorioMigracaoCacheMetadados",
    "ResultadoValidacao",
]
