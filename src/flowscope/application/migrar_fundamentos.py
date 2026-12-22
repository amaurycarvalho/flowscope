"""Caso de uso explícito de migração/cutover do domínio ``fundamentos``."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_FUNDAMENTOS

FundamentalMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoFundamentos = RelatorioMigracaoDominio


class MigrarFundamentosUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita do domínio de fundamentos."""

    def __init__(self: MigrarFundamentosUseCase, gateway: MigracaoDominioGateway) -> None:
        """Recebe o gateway de migração de fundamentos."""
        super().__init__(gateway, DOMINIO_FUNDAMENTOS)


__all__ = [
    "FundamentalMigrationGateway",
    "MigrarFundamentosUseCase",
    "RelatorioMigracaoFundamentos",
    "ResultadoValidacao",
]
