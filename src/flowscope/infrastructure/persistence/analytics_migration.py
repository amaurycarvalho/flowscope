"""Gateway de infraestrutura para migração e cutover dos motores analíticos."""

from __future__ import annotations

from flowscope.application.migrar_motores_analiticos import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_MOTORES_ANALITICOS
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_equivalence import (
    AnalyticsEquivalenceValidator,
)
from flowscope.infrastructure.persistence.analytics_importers import (
    AnalyticsLegacyImporter,
)
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths


class MotoresAnaliticosMigrationService:
    """Executa importação, validação, cutover e rollback analíticos."""

    def __init__(
        self: MotoresAnaliticosMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: AnalyticsRepository | None = None,
        codec: AnalyticsCodec | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._codec = codec or AnalyticsCodec()
        self._repo = repo or AnalyticsRepository(
            manager, codec=self._codec
        )
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: MotoresAnaliticosMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_MOTORES_ANALITICOS, self._paths)

    def active_source(self: MotoresAnaliticosMigrationService) -> str:
        """Retorna a fonte ativa do domínio analítico."""
        return self._cutover.active_source(DOMINIO_MOTORES_ANALITICOS)

    def importar_legado(
        self: MotoresAnaliticosMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa os históricos JSONL legados dos motores."""
        relatorios = AnalyticsLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            codec=self._codec,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: MotoresAnaliticosMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = AnalyticsEquivalenceValidator(
            self._repo, self._paths, codec=self._codec
        ).validar()
        self._cutover.validate_domain(
            DOMINIO_MOTORES_ANALITICOS, report.checks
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
        self: MotoresAnaliticosMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_MOTORES_ANALITICOS)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: MotoresAnaliticosMigrationService,
    ) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_MOTORES_ANALITICOS)

    def estado(self: MotoresAnaliticosMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_MOTORES_ANALITICOS,
            "active_source": self.active_source(),
        }


__all__ = ["MotoresAnaliticosMigrationService"]
