"""Fachada operacional da persistência para CLI e GUI."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

from flowscope.application.persistence_ports import BackupInfo
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.diagnostico_operacional import (
    DiagnosticoOperacional,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceRestoreError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.housekeeping_config import (
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.integrity_service import (
    IntegrityService,
)
from flowscope.infrastructure.persistence.maintenance_service import (
    MaintenanceService,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.restore_advisor import RestoreAdvisor
from flowscope.infrastructure.persistence.retention_service import (
    RetentionService,
)

_LOGGER = logging.getLogger("flowscope")


class PersistenceOperations:
    """Orquestra operações nomeadas de persistência sem SQL livre."""

    def __init__(
        self: PersistenceOperations,
        manager: DatabaseManager,
        paths: DataPaths,
        backup: object,
        *,
        diagnostics: DiagnosticoOperacional | None = None,
        maintenance: MaintenanceService | None = None,
        integrity: IntegrityService | None = None,
        retention: RetentionService | None = None,
        restore_advisor: RestoreAdvisor | None = None,
        logger_: logging.Logger | None = None,
    ) -> None:
        """Recebe o runtime e os serviços operacionais."""
        self._manager = manager
        self._paths = paths
        self._backup = backup
        self._diagnostics = diagnostics or DiagnosticoOperacional(
            manager, paths
        )
        self._maintenance = maintenance or MaintenanceService(
            manager, paths, backup
        )
        self._integrity = integrity or IntegrityService(
            manager,
            paths,
            journal=self._maintenance.journal,
        )
        self._retention = retention or RetentionService(manager, paths)
        self._restore_advisor = restore_advisor or RestoreAdvisor(manager)
        self._logger = logger_ or _LOGGER

    @property
    def backup_service(self: PersistenceOperations) -> object:
        """Expõe o serviço de backup usado pela fachada."""
        return self._backup

    def diagnostico(self: PersistenceOperations) -> dict[str, object]:
        """Retorna o relatório operacional read-only."""
        return self._diagnostics.relatorio()

    def integridade(
        self: PersistenceOperations, arquivo: Path | str | None = None
    ) -> dict[str, object]:
        """Verifica integridade do banco principal ou de arquivo candidato."""
        return self._integrity.verificar(arquivo)

    def backup(
        self: PersistenceOperations, rotulo: str | None = None
    ) -> dict[str, object]:
        """Gera backup manual verificado e devolve seus metadados."""
        try:
            info = self._backup.create_backup(label=rotulo)  # type: ignore[attr-defined]
        except Exception as exc:
            self._logger.error(
                "Backup manual falhou: %s", type(exc).__name__
            )
            raise
        return {"sucesso": True, "backup": _backup_para_dict(info)}

    def restaurar(
        self: PersistenceOperations,
        arquivo: Path | str,
        *,
        confirmado: bool = False,
    ) -> dict[str, object]:
        """Restaura backup com confirmação, validação e bloqueio guiado."""
        if not confirmado:
            self._logger.warning(
                "Restauração recusada: confirmação explícita ausente"
            )
            raise PersistenceValidationError(
                "Restauração exige confirmação explícita (--confirmar)"
            )
        comparacao = self._restore_advisor.avaliar(arquivo)
        bloqueio = comparacao.get("bloqueio")
        if isinstance(bloqueio, dict):
            self._logger.warning(
                "Restauração bloqueada: %s", bloqueio.get("motivo")
            )
            raise PersistenceRestoreError(
                str(bloqueio.get("mensagem", "Restauração bloqueada"))
            )
        candidato = Path(arquivo)
        try:
            self._backup.restore_backup(candidato)  # type: ignore[attr-defined]
        except Exception as exc:
            self._logger.error(
                "Restauração falhou: %s", type(exc).__name__
            )
            raise
        self._logger.info("Restauração concluída com sucesso")
        return {
            "sucesso": True,
            "restaurado_de": str(candidato),
            "comparacao": comparacao,
        }

    def manutencao_otimizar(self: PersistenceOperations) -> dict[str, object]:
        """Executa manutenção ``optimize`` explícita."""
        return self._maintenance.otimizar()

    def manutencao_checkpoint(self: PersistenceOperations) -> dict[str, object]:
        """Executa checkpoint truncado explícito sob exclusividade."""
        return self._maintenance.checkpoint(modo="TRUNCATE")

    def manutencao_vacuum(
        self: PersistenceOperations, *, confirmado: bool = False
    ) -> dict[str, object]:
        """Executa VACUUM explícito somente com confirmação."""
        if not confirmado:
            self._logger.warning(
                "VACUUM recusado: confirmação explícita ausente"
            )
        return self._maintenance.vacuum(confirmado=confirmado)

    def retencao(
        self: PersistenceOperations, *, dry_run: bool = False
    ) -> dict[str, object]:
        """Aplica ou simula a retenção por allowlist."""
        return self._retention.executar(dry_run=dry_run)

    def configuracao(self: PersistenceOperations) -> object:
        """Retorna a configuração efetiva do bloco ``persistence``."""
        return ler_configuracao_persistence(self._paths)


def _backup_para_dict(info: BackupInfo | object) -> dict[str, object]:
    """Serializa metadados de backup de forma tolerante a fakes."""
    path = getattr(info, "path", None)
    created_at = getattr(info, "created_at", None)
    if isinstance(created_at, datetime):
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        created_at = created_at.astimezone(UTC).isoformat()
    return {
        "path": str(path) if path is not None else None,
        "created_at": str(created_at) if created_at is not None else None,
        "size_bytes": getattr(info, "size_bytes", 0),
        "schema_version": getattr(info, "schema_version", None),
        "sha256": getattr(info, "sha256", None),
    }


__all__ = ["PersistenceOperations"]
