"""Gateway de infraestrutura para migração e cutover de documentos/notícias."""

from __future__ import annotations

from flowscope.application.migrar_documentos_noticias import ResultadoValidacao
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.documents_equivalence import (
    DocumentsEquivalenceValidator,
)
from flowscope.infrastructure.persistence.documents_importers import (
    DocumentsLegacyImporter,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
)
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths


class DocumentosNoticiasMigrationService:
    """Executa importação, equivalência, cutover e rollback do domínio."""

    def __init__(
        self: DocumentosNoticiasMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: object,
        *,
        repo: DocumentsRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or DocumentsRepository(manager)
        self._cutover = CutoverService(
            manager, paths, backup_service  # type: ignore[arg-type]
        )
        self._framework = ImportFramework(manager, app_version=app_version)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: DocumentosNoticiasMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_DOCUMENTOS_NOTICIAS, self._paths)

    def active_source(self: DocumentosNoticiasMigrationService) -> str:
        """Retorna a fonte ativa do domínio documentos/notícias."""
        return self._cutover.active_source(DOMINIO_DOCUMENTOS_NOTICIAS)

    def importar_legado(
        self: DocumentosNoticiasMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa os stores legados e reconstrói o FTS ao final."""
        relatorios = DocumentsLegacyImporter(
            self._framework, self._repo, self._paths
        ).importar(batch_size=self._batch_size)
        self._repo.reconstruir_fts()
        self._repo.reconciliar_evidencias_proventos()
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: DocumentosNoticiasMigrationService,
    ) -> ResultadoValidacao:
        """Valida equivalência legado x banco e registra o resultado."""
        report = DocumentsEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(
            DOMINIO_DOCUMENTOS_NOTICIAS, report.checks
        )
        return ResultadoValidacao(
            passed=report.passed,
            checks=tuple(
                {
                    "name": check.name,
                    "passed": check.passed,
                    "details": check.details,
                }
                for check in report.checks
            ),
        )

    def executar_cutover(
        self: DocumentosNoticiasMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_DOCUMENTOS_NOTICIAS)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: DocumentosNoticiasMigrationService,
    ) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_DOCUMENTOS_NOTICIAS)

    def estado(self: DocumentosNoticiasMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado do cutover."""
        return {
            "dominio": DOMINIO_DOCUMENTOS_NOTICIAS,
            "active_source": self.active_source(),
            "fts_documentos": self._repo.contar_busca(),
        }


__all__ = ["DocumentosNoticiasMigrationService"]
