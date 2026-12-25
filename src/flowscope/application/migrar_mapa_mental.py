"""Caso de uso explícito de migração/cutover do domínio ``mapa_mental``."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_MAPA_MENTAL

MapaMentalMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoMapaMental = RelatorioMigracaoDominio


class MigrarMapaMentalUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita do domínio do mapa mental."""

    def __init__(
        self: MigrarMapaMentalUseCase, gateway: MigracaoDominioGateway
    ) -> None:
        """Recebe o gateway de migração do mapa mental."""
        super().__init__(gateway, DOMINIO_MAPA_MENTAL)


__all__ = [
    "MapaMentalMigrationGateway",
    "MigrarMapaMentalUseCase",
    "RelatorioMigracaoMapaMental",
    "ResultadoValidacao",
]
