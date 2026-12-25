"""Gateway de infraestrutura para migração e cutover de fundamentos."""

from __future__ import annotations

from flowscope.application.migrar_fundamentos import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_FUNDAMENTOS
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.fundamental_equivalence import (
    FundamentalEquivalenceValidator,
)
from flowscope.infrastructure.persistence.fundamental_importers import (
    FundamentalLegacyImporter,
)
from flowscope.infrastructure.persistence.fundamental_repository import (
    FundamentalHistoryRepository,
)
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths


class FundamentalMigrationService:
    """Executa importação, validação, cutover e rollback de fundamentos."""

    def __init__(
        self: FundamentalMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: FundamentalHistoryRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or FundamentalHistoryRepository(manager)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: FundamentalMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_FUNDAMENTOS, self._paths)

    def active_source(self: FundamentalMigrationService) -> str:
        """Retorna a fonte ativa do domínio de fundamentos."""
        return self._cutover.active_source(DOMINIO_FUNDAMENTOS)

    def importar_legado(
        self: FundamentalMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa todas as observações legadas de fundamentos."""
        relatorios = FundamentalLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: FundamentalMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = FundamentalEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(DOMINIO_FUNDAMENTOS, report.checks)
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
        self: FundamentalMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_FUNDAMENTOS)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: FundamentalMigrationService,
    ) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_FUNDAMENTOS)

    def estado(self: FundamentalMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_FUNDAMENTOS,
            "active_source": self.active_source(),
        }


__all__ = ["FundamentalMigrationService"]
