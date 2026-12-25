"""Gateway de infraestrutura para migração e cutover de Performance."""

from __future__ import annotations

from flowscope.application.migrar_motores_analiticos import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_PERFORMANCE
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.performance_codecs import (
    PerformanceCodec,
)
from flowscope.infrastructure.persistence.performance_equivalence import (
    PerformanceEquivalenceValidator,
)
from flowscope.infrastructure.persistence.performance_importers import (
    PerformanceLegacyImporter,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)


class PerformanceMigrationService:
    """Executa importação, validação e cutover one-way de Performance."""

    def __init__(
        self: PerformanceMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: PerformanceRepository | None = None,
        codec: PerformanceCodec | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._codec = codec or PerformanceCodec()
        self._repo = repo or PerformanceRepository(manager, codec=self._codec)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: PerformanceMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_PERFORMANCE, self._paths)

    def active_source(self: PerformanceMigrationService) -> str:
        """Retorna a fonte ativa do domínio ``performance``."""
        return self._cutover.active_source(DOMINIO_PERFORMANCE)

    def importar_legado(
        self: PerformanceMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa snapshot e caches legados de Performance."""
        relatorios = PerformanceLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            codec=self._codec,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: PerformanceMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência."""
        report = PerformanceEquivalenceValidator(
            self._repo, self._paths, codec=self._codec
        ).validar()
        self._cutover.validate_domain(DOMINIO_PERFORMANCE, report.checks)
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
        self: PerformanceMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_PERFORMANCE)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: PerformanceMigrationService,
    ) -> None:
        """Restaura o backup para recuperação de dados mantendo SQLite ativo."""
        self._cutover.restaurar_backup(DOMINIO_PERFORMANCE)

    def estado(self: PerformanceMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_PERFORMANCE,
            "active_source": self.active_source(),
        }


__all__ = ["PerformanceMigrationService"]
