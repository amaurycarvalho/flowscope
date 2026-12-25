"""Gateway de infraestrutura para migração/cutover de metadados de cache."""

from __future__ import annotations

from flowscope.application.migrar_motores_analiticos import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_CACHE_METADADOS
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)
from flowscope.infrastructure.persistence.cache_metadata_equivalence import (
    CacheMetadataEquivalenceValidator,
)
from flowscope.infrastructure.persistence.cache_metadata_importers import (
    CacheMetadataLegacyImporter,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths


class CacheMetadataMigrationService:
    """Executa importação, validação e cutover one-way dos metadados."""

    def __init__(
        self: CacheMetadataMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: CacheEstadoRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or CacheEstadoRepository(
            manager, paths.cache_dir
        )
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: CacheMetadataMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_CACHE_METADADOS, self._paths)

    def active_source(self: CacheMetadataMigrationService) -> str:
        """Retorna a fonte ativa do domínio ``cache_metadados``."""
        return self._cutover.active_source(DOMINIO_CACHE_METADADOS)

    def importar_legado(
        self: CacheMetadataMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa os metadados de frescor legados."""
        relatorios = CacheMetadataLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: CacheMetadataMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência."""
        report = CacheMetadataEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(DOMINIO_CACHE_METADADOS, report.checks)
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
        self: CacheMetadataMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_CACHE_METADADOS)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: CacheMetadataMigrationService,
    ) -> None:
        """Restaura o backup para recuperação de dados mantendo SQLite ativo."""
        self._cutover.restaurar_backup(DOMINIO_CACHE_METADADOS)

    def estado(self: CacheMetadataMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_CACHE_METADADOS,
            "active_source": self.active_source(),
        }


__all__ = ["CacheMetadataMigrationService"]
