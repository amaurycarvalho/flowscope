"""Inicialização da fundação de persistência nos pontos de composição."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from flowscope.application.persistence_ports import BackupPort, IntegrityPort
from flowscope.infrastructure.persistence import backup as backup_module
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.diagnostics import PersistenceDiagnostics
from flowscope.infrastructure.persistence.errors import PersistenceMigrationError
from flowscope.infrastructure.persistence.housekeeping_config import (
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.migrations.definitions import (
    default_migrations,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    Migration,
    MigrationRunner,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_LOGGER = logging.getLogger("flowscope")

_UNSET = object()


@dataclass(frozen=True)
class PersistenceRuntime:
    """Componentes inicializados da persistência local."""

    paths: DataPaths
    manager: DatabaseManager
    backup: BackupPort
    integrity: IntegrityPort
    diagnostics: PersistenceDiagnostics
    migrations: MigrationRunner
    schema_version: int


def initialize_persistence(
    paths: DataPaths | None = None,
    *,
    app_version: str = "unknown",
    migrations: Sequence[Migration] | None = None,
    backup_retention_count: int | None | object = _UNSET,
    backup_retention_days: int | None | object = _UNSET,
    logger: logging.Logger | None = None,
) -> PersistenceRuntime:
    """Inicializa banco, migrações, backup, integridade e diagnóstico."""
    resolved_paths = paths or DataPaths.resolve()
    resolved_paths.data_dir.mkdir(parents=True, exist_ok=True)
    resolved_paths.backups_dir.mkdir(parents=True, exist_ok=True)
    configuracao = ler_configuracao_persistence(resolved_paths)
    manager = DatabaseManager(
        resolved_paths.db_path,
        wal_autocheckpoint=configuracao.wal_autocheckpoint,
        journal_size_limit=configuracao.journal_size_limit,
    )
    retencao_quantidade = (
        configuracao.backup_retention_count
        if backup_retention_count is _UNSET
        else backup_retention_count
    )
    retencao_dias = (
        configuracao.backup_retention_days
        if backup_retention_days is _UNSET
        else backup_retention_days
    )
    migration_list = (
        tuple(migrations) if migrations is not None else default_migrations()
    )
    maxima = max((m.version for m in migration_list), default=0)
    backup_service = backup_module.BackupService(
        manager,
        resolved_paths,
        retention_count=retencao_quantidade,  # type: ignore[arg-type]
        retention_days=retencao_dias,  # type: ignore[arg-type]
        expected_schema_version=maxima,
    )
    runner = MigrationRunner(
        manager,
        migration_list,
        backup_service=backup_service,
        app_version=app_version,
    )
    try:
        runner.run()
    except PersistenceMigrationError as exc:
        (logger or _LOGGER).error(
            "Inicialização da persistência interrompida: %s", exc
        )
        raise
    diagnostics = PersistenceDiagnostics(manager, app_version=app_version)
    snapshot = diagnostics.snapshot()
    diagnostics.log_startup(snapshot, logger=logger)
    return PersistenceRuntime(
        paths=resolved_paths,
        manager=manager,
        backup=backup_service,
        integrity=IntegrityChecker(manager),
        diagnostics=diagnostics,
        migrations=runner,
        schema_version=runner.latest_version,
    )


def initialize_default_persistence(
    *,
    app_version: str = "unknown",
    logger: logging.Logger | None = None,
) -> PersistenceRuntime:
    """Inicializa a persistência com os caminhos padrão da plataforma."""
    return initialize_persistence(
        DataPaths.resolve(), app_version=app_version, logger=logger
    )


def is_initialized(paths: DataPaths | None = None) -> bool:
    """Indica se o arquivo de banco da fundação já existe no caminho dado."""
    resolved = paths or DataPaths.resolve()
    return Path(resolved.db_path).exists()


__all__ = [
    "PersistenceRuntime",
    "initialize_default_persistence",
    "initialize_persistence",
    "is_initialized",
]
