"""Caso de uso explícito de migração/cutover do domínio de Performance."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_PERFORMANCE

PerformanceMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoPerformance = RelatorioMigracaoDominio


class MigrarPerformanceUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita de Performance."""

    def __init__(
        self: MigrarPerformanceUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração de Performance."""
        super().__init__(gateway, DOMINIO_PERFORMANCE)


__all__ = [
    "MigrarPerformanceUseCase",
    "PerformanceMigrationGateway",
    "RelatorioMigracaoPerformance",
    "ResultadoValidacao",
]
