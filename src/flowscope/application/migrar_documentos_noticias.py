"""Caso de uso explícito de migração/cutover de documentos/notícias."""

from __future__ import annotations

from flowscope.application.migrar_dominio import (
    MigracaoDominioGateway,
    MigrarDominioUseCase,
    RelatorioMigracaoDominio,
    ResultadoValidacao,
)
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS

DocumentosNoticiasMigrationGateway = MigracaoDominioGateway
RelatorioMigracaoDocumentosNoticias = RelatorioMigracaoDominio


class MigrarDocumentosNoticiasUseCase(MigrarDominioUseCase):
    """Orquestra a migração explícita de documentos/notícias."""

    def __init__(
        self: MigrarDocumentosNoticiasUseCase,
        gateway: MigracaoDominioGateway,
    ) -> None:
        """Recebe o gateway de migração do domínio."""
        super().__init__(gateway, DOMINIO_DOCUMENTOS_NOTICIAS)


__all__ = [
    "DocumentosNoticiasMigrationGateway",
    "MigrarDocumentosNoticiasUseCase",
    "RelatorioMigracaoDocumentosNoticias",
    "ResultadoValidacao",
]
