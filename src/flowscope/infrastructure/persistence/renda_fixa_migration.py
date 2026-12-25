"""Gateway de infraestrutura para migração e cutover de direitos."""

from __future__ import annotations

from flowscope.application.migrar_direitos_obrigacoes import (
    ResultadoValidacao,
)
from flowscope.application.persistence_ports import BackupPort
from flowscope.domain.persistence import DOMINIO_DIREITOS_OBRIGACOES
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.legacy_presence import dominio_tem_legado
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.renda_fixa_equivalence import (
    RendaFixaEquivalenceValidator,
)
from flowscope.infrastructure.persistence.renda_fixa_importers import (
    DireitosLegacyImporter,
)
from flowscope.infrastructure.persistence.renda_fixa_repository import (
    TitulosSQLiteRepository,
)


class DireitosObrigacoesMigrationService:
    """Executa importação, validação, cutover e rollback de direitos."""

    def __init__(
        self: DireitosObrigacoesMigrationService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
        *,
        repo: TitulosSQLiteRepository | None = None,
        app_version: str = "unknown",
        batch_size: int = 100,
    ) -> None:
        """Recebe gerenciador, caminhos, backup, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or TitulosSQLiteRepository(manager)
        self._cutover = CutoverService(manager, paths, backup_service)
        self._app_version = app_version
        self._batch_size = batch_size

    def possui_legado(self: DireitosObrigacoesMigrationService) -> bool:
        """Indica se há arquivos legados elegíveis para este domínio."""
        return dominio_tem_legado(DOMINIO_DIREITOS_OBRIGACOES, self._paths)

    def active_source(self: DireitosObrigacoesMigrationService) -> str:
        """Retorna a fonte ativa do domínio de direitos e obrigações."""
        return self._cutover.active_source(DOMINIO_DIREITOS_OBRIGACOES)

    def importar_legado(
        self: DireitosObrigacoesMigrationService,
    ) -> tuple[dict[str, object], ...]:
        """Importa todos os snapshots legados de direitos e obrigações."""
        relatorios = DireitosLegacyImporter(
            self._manager,
            self._paths,
            self._repo,
            app_version=self._app_version,
        ).importar(batch_size=self._batch_size)
        return tuple(relatorio.as_dict() for relatorio in relatorios)

    def validar_equivalencia(
        self: DireitosObrigacoesMigrationService,
    ) -> ResultadoValidacao:
        """Executa e registra a validação de equivalência do domínio."""
        report = RendaFixaEquivalenceValidator(
            self._repo, self._paths
        ).validar()
        self._cutover.validate_domain(DOMINIO_DIREITOS_OBRIGACOES, report.checks)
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
        self: DireitosObrigacoesMigrationService,
    ) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        resultado = self._cutover.cutover(DOMINIO_DIREITOS_OBRIGACOES)
        return {
            "active_source": resultado.active_source,
            "legacy_source": resultado.legacy_source,
            "backup_path": str(resultado.backup_path),
        }

    def executar_rollback(
        self: DireitosObrigacoesMigrationService,
    ) -> None:
        """Restaura o backup do cutover e volta para o legado."""
        self._cutover.rollback(DOMINIO_DIREITOS_OBRIGACOES)

    def estado(self: DireitosObrigacoesMigrationService) -> dict[str, object]:
        """Retorna um resumo serializável do estado atual do cutover."""
        return {
            "dominio": DOMINIO_DIREITOS_OBRIGACOES,
            "active_source": self.active_source(),
        }


__all__ = ["DireitosObrigacoesMigrationService"]
