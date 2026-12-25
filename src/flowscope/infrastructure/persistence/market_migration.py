"""Gateway de infraestrutura para migração e cutover do domínio de mercado."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from flowscope.application.migrar_mercado import ResultadoValidacao
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.market import DOMINIO_MERCADO
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.market_equivalence import (
    MarketEquivalenceValidator,
)
from flowscope.infrastructure.persistence.market_importers import (
    MarketLegacyImporter,
)
from flowscope.infrastructure.persistence.market_repositories import (
    MarketRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths


class MarketMigrationService:
    """Executa importação, validação, cutover e rollback do mercado."""

    def __init__(
        self: MarketMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: MarketRepository | None = None,
        app_version: str = "unknown",
        proventos_esperados: Mapping[str, Sequence[Mapping[str, object]]]
        | None = None,
    ) -> None:
        """Recebe gerenciador, caminhos, backup e versão da aplicação."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or MarketRepository(manager)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._proventos_esperados = proventos_esperados

    def possui_legado(self: MarketMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_MERCADO, self._paths)

    def active_source(self: MarketMigrationService) -> str:
        """Retorna a fonte ativa do domínio de mercado."""
        return self._cutover.active_source(DOMINIO_MERCADO)

    def importar_legado(self: MarketMigrationService) -> tuple[dict[str, object], ...]:
        """Importa todos os stores legados de mercado."""
        relatorios = MarketLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar()
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(self: MarketMigrationService) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = MarketEquivalenceValidator(
            self._repo,
            self._paths,
            proventos_esperados=self._proventos_esperados,
        ).validar()
        self._cutover.validate_domain(DOMINIO_MERCADO, report.checks)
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

    def executar_cutover(self: MarketMigrationService) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_MERCADO)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(self: MarketMigrationService) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_MERCADO)

    def estado(self: MarketMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_MERCADO,
            "active_source": self.active_source(),
        }


__all__ = ["MarketMigrationService"]
