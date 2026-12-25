"""Caso de uso explícito de migração/cutover do domínio analítico."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_MOTORES_ANALITICOS

MotoresAnaliticosMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoMotoresAnaliticos = RelatorioMigracaoDominio


class MigrarMotoresAnaliticosUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita dos motores analíticos."""

    def __init__(
        self: MigrarMotoresAnaliticosUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração do domínio analítico."""
        super().__init__(gateway, DOMINIO_MOTORES_ANALITICOS)


__all__ = [
    "MigrarMotoresAnaliticosUseCase",
    "MotoresAnaliticosMigrationGateway",
    "RelatorioMigracaoMotoresAnaliticos",
    "ResultadoValidacao",
]
