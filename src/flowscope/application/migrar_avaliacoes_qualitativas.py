"""Caso de uso explícito de migração/cutover das avaliações qualitativas."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_AVALIACOES_QUALITATIVAS

AvaliacoesQualitativasMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoAvaliacoesQualitativas = RelatorioMigracaoDominio


class MigrarAvaliacoesQualitativasUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita das avaliações qualitativas."""

    def __init__(
        self: MigrarAvaliacoesQualitativasUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração das avaliações qualitativas."""
        super().__init__(gateway, DOMINIO_AVALIACOES_QUALITATIVAS)


__all__ = [
    "AvaliacoesQualitativasMigrationGateway",
    "MigrarAvaliacoesQualitativasUseCase",
    "RelatorioMigracaoAvaliacoesQualitativas",
    "ResultadoValidacao",
]
