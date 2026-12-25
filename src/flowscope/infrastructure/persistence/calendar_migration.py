"""Gateway de infraestrutura para migração e cutover do calendário."""

from __future__ import annotations

from flowscope.application.migrar_motores_analiticos import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_CALENDARIO
from flowscope.infrastructure.persistence.calendar_equivalence import (
    CalendarEquivalenceValidator,
)
from flowscope.infrastructure.persistence.calendar_importers import (
    CalendarLegacyImporter,
)
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths


class CalendarMigrationService:
    """Executa importação, validação e cutover one-way do calendário."""

    def __init__(
        self: CalendarMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: CalendarSQLiteRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or CalendarSQLiteRepository(manager, paths)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: CalendarMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_CALENDARIO, self._paths)

    def active_source(self: CalendarMigrationService) -> str:
        """Retorna a fonte ativa do domínio ``calendario``."""
        return self._cutover.active_source(DOMINIO_CALENDARIO)

    def importar_legado(
        self: CalendarMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa os arquivos de ano do calendário legado."""
        relatorios = CalendarLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: CalendarMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência."""
        report = CalendarEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(DOMINIO_CALENDARIO, report.checks)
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
        self: CalendarMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_CALENDARIO)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: CalendarMigrationService,
    ) -> None:
        """Restaura o backup para recuperação de dados mantendo SQLite ativo."""
        self._cutover.restaurar_backup(DOMINIO_CALENDARIO)

    def estado(self: CalendarMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_CALENDARIO,
            "active_source": self.active_source(),
        }


__all__ = ["CalendarMigrationService"]
