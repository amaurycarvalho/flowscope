"""Caso de uso explícito de migração/cutover do domínio de direitos."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_DIREITOS_OBRIGACOES

DireitosObrigacoesMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoDireitosObrigacoes = RelatorioMigracaoDominio


class MigrarDireitosObrigacoesUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita de direitos e obrigações."""

    def __init__(
        self: MigrarDireitosObrigacoesUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração de direitos e obrigações."""
        super().__init__(gateway, DOMINIO_DIREITOS_OBRIGACOES)


__all__ = [
    "DireitosObrigacoesMigrationGateway",
    "MigrarDireitosObrigacoesUseCase",
    "RelatorioMigracaoDireitosObrigacoes",
    "ResultadoValidacao",
]
