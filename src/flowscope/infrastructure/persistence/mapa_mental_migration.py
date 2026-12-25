"""Gateways de infraestrutura para migração e cutover da Etapa 6."""

from __future__ import annotations

from flowscope.application.migrar_avaliacoes_qualitativas import (
    ResultadoValidacao,
)
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import (
    DOMINIO_AVALIACOES_QUALITATIVAS,
    DOMINIO_MAPA_MENTAL,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.mapa_mental_equivalence import (
    MindMapEquivalenceValidator,
    QualitativeEquivalenceValidator,
)
from flowscope.infrastructure.persistence.mapa_mental_importers import (
    MindMapLegacyImporter,
    QualitativeLegacyImporter,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.qualitativas_repository import (
    QualitativeEvaluationRepository,
)


class MapaMentalMigrationService:
    """Executa importação, validação, cutover e rollback do mapa mental."""

    def __init__(
        self: MapaMentalMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: MindMapRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or MindMapRepository(manager)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: MapaMentalMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_MAPA_MENTAL, self._paths)

    def active_source(self: MapaMentalMigrationService) -> str:
        """Retorna a fonte ativa do domínio ``mapa_mental``."""
        return self._cutover.active_source(DOMINIO_MAPA_MENTAL)

    def importar_legado(
        self: MapaMentalMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa os mapas mentais legados."""
        relatorios = MindMapLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: MapaMentalMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = MindMapEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(DOMINIO_MAPA_MENTAL, report.checks)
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
        self: MapaMentalMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_MAPA_MENTAL)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(self: MapaMentalMigrationService) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_MAPA_MENTAL)

    def estado(self: MapaMentalMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado do cutover."""
        return {
            "dominio": DOMINIO_MAPA_MENTAL,
            "active_source": self.active_source(),
        }


class AvaliacoesQualitativasMigrationService:
    """Executa importação, validação, cutover e rollback das qualitativas."""

    def __init__(
        self: AvaliacoesQualitativasMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: QualitativeEvaluationRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or QualitativeEvaluationRepository(manager)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(
        self: AvaliacoesQualitativasMigrationService,
    ) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(
            DOMINIO_AVALIACOES_QUALITATIVAS, self._paths
        )

    def active_source(
        self: AvaliacoesQualitativasMigrationService,
    ) -> str:
        """Retorna a fonte ativa do domínio das qualitativas."""
        return self._cutover.active_source(
            DOMINIO_AVALIACOES_QUALITATIVAS
        )

    def importar_legado(
        self: AvaliacoesQualitativasMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa as avaliações qualitativas legadas."""
        relatorios = QualitativeLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: AvaliacoesQualitativasMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = QualitativeEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(
            DOMINIO_AVALIACOES_QUALITATIVAS, report.checks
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
        self: AvaliacoesQualitativasMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(
            DOMINIO_AVALIACOES_QUALITATIVAS
        )
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: AvaliacoesQualitativasMigrationService,
    ) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_AVALIACOES_QUALITATIVAS)

    def estado(
        self: AvaliacoesQualitativasMigrationService,
    ) -> dict[str, object]:
        """Retorna um resumo serializável do estado do cutover."""
        return {
            "dominio": DOMINIO_AVALIACOES_QUALITATIVAS,
            "active_source": self.active_source(),
        }


__all__ = [
    "AvaliacoesQualitativasMigrationService",
    "MapaMentalMigrationService",
]
