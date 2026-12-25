"""Caso de uso explícito de migração/cutover do domínio do calendário."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_CALENDARIO

CalendarMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoCalendario = RelatorioMigracaoDominio


class MigrarCalendarioUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita do calendário."""

    def __init__(
        self: MigrarCalendarioUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração do calendário."""
        super().__init__(gateway, DOMINIO_CALENDARIO)


__all__ = [
    "CalendarMigrationGateway",
    "MigrarCalendarioUseCase",
    "RelatorioMigracaoCalendario",
    "ResultadoValidacao",
]
