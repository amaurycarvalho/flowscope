"""Runner de migrações de schema ordenadas, transacionais e determinísticas."""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from flowscope.application.persistence_ports import BackupPort
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceMigrationError,
)
from flowscope.infrastructure.persistence.schema_meta import TABELA_MIGRATIONS
from flowscope.infrastructure.persistence.sql import execute as execute_sql

_LOGGER = logging.getLogger("flowscope")

_DDL_CONTROLE = f"""
CREATE TABLE IF NOT EXISTS {TABELA_MIGRATIONS} (
    id TEXT PRIMARY KEY,
    version INTEGER NOT NULL UNIQUE,
    checksum TEXT NOT NULL,
    applied_at TEXT NOT NULL,
    app_version TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class Migration:
    """Migração de schema versionada com identificador e checksum."""

    id: str
    version: int
    description: str
    sql: str

    @property
    def checksum(self: Migration) -> str:
        """Calcula o checksum estável do SQL da migração."""
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


class MigrationRunner:
    """Aplica migrações pendentes com controle de checksum e backup prévio."""

    def __init__(
        self: MigrationRunner,
        manager: DatabaseManager,
        migrations: tuple[Migration, ...] | list[Migration],
        *,
        backup_service: BackupPort | None = None,
        app_version: str = "unknown",
    ) -> None:
        """Organiza as migrações em ordem determinística e valida unicidade."""
        self._manager = manager
        self._migrations = tuple(sorted(migrations, key=lambda m: (m.version, m.id)))
        self._backup = backup_service
        self._app_version = app_version
        self._validate_migrations()

    @property
    def migrations(self: MigrationRunner) -> tuple[Migration, ...]:
        """Lista ordenada de migrações configuradas."""
        return self._migrations

    @property
    def latest_version(self: MigrationRunner) -> int:
        """Maior versão de schema definida pelas migrações configuradas."""
        return self._migrations[-1].version if self._migrations else 0

    def run(self: MigrationRunner) -> tuple[str, ...]:
        """Aplica todas as migrações pendentes e devolve os IDs aplicados."""
        self._ensure_control_table()
        with self._manager.connection() as connection:
            applied = self._applied(connection)
        self._validate_applied(applied)
        pendentes = [
            migration
            for migration in self._migrations
            if migration.id not in applied
        ]
        if not pendentes:
            return ()
        self._backup_before_migrations()
        aplicadas: list[str] = []
        for migration in pendentes:
            self._apply_one(migration)
            aplicadas.append(migration.id)
        return tuple(aplicadas)

    def applied_ids(self: MigrationRunner) -> dict[str, dict[str, Any]]:
        """Retorna as migrações aplicadas indexadas por identificador."""
        self._ensure_control_table()
        with self._manager.connection() as connection:
            return self._applied(connection)

    def _ensure_control_table(self: MigrationRunner) -> None:
        """Cria a tabela de controle de migrações, se ainda não existir."""
        try:
            with self._manager.write_transaction() as connection:
                execute_sql(connection, _DDL_CONTROLE)
        except PersistenceError as exc:
            raise PersistenceMigrationError(
                f"Falha ao criar controle de migrações: {exc}"
            ) from exc

    def _applied(
        self: MigrationRunner, connection: sqlite3.Connection
    ) -> dict[str, dict[str, Any]]:
        """Lê os registros da tabela de controle."""
        linhas = connection.execute(
            f"SELECT id, version, checksum, applied_at, app_version "
            f"FROM {TABELA_MIGRATIONS}"
        ).fetchall()
        return {
            str(linha[0]): {
                "id": str(linha[0]),
                "version": int(linha[1]),
                "checksum": str(linha[2]),
                "applied_at": str(linha[3]),
                "app_version": str(linha[4]),
            }
            for linha in linhas
        }

    def _validate_migrations(self: MigrationRunner) -> None:
        """Rejeita IDs/versões duplicados ou versões inválidas na configuração."""
        ids: set[str] = set()
        versoes: set[int] = set()
        for migration in self._migrations:
            if not migration.id or not isinstance(migration.version, int):
                raise PersistenceMigrationError(
                    f"Migração inválida: {migration!r}"
                )
            if migration.version <= 0:
                raise PersistenceMigrationError(
                    f"Versão de migração deve ser positiva: {migration.id}"
                )
            if migration.id in ids or migration.version in versoes:
                raise PersistenceMigrationError(
                    f"Migração duplicada: {migration.id} (v{migration.version})"
                )
            ids.add(migration.id)
            versoes.add(migration.version)

    def _validate_applied(self: MigrationRunner, applied: dict[str, dict[str, Any]]) -> None:
        """Detecta migração desconhecida ou checksum divergente."""
        por_id = {migration.id: migration for migration in self._migrations}
        for migration_id, registro in applied.items():
            configurada = por_id.get(migration_id)
            if configurada is None:
                raise PersistenceMigrationError(
                    f"Migração aplicada desconhecida pela versão atual: {migration_id}"
                )
            if registro["checksum"] != configurada.checksum:
                raise PersistenceMigrationError(
                    f"Checksum divergente para migração já aplicada: {migration_id}"
                )

    def _backup_before_migrations(self: MigrationRunner) -> None:
        """Gera backup automático antes de aplicar migrações pendentes."""
        if self._backup is None:
            return
        try:
            info = self._backup.create_backup(label="pre-migration")
            _LOGGER.info("Backup pré-migração criado em %s", info.path)
        except PersistenceError as exc:
            raise PersistenceMigrationError(
                f"Backup obrigatório antes de migração falhou: {exc}"
            ) from exc

    def _apply_one(self: MigrationRunner, migration: Migration) -> None:
        """Aplica uma migração em transação própria ou para em falha segura."""
        try:
            with self._manager.write_transaction() as connection:
                for statement in _split_sql_statements(migration.sql):
                    connection.execute(statement)
                connection.execute(
                    f"INSERT INTO {TABELA_MIGRATIONS} "
                    "(id, version, checksum, applied_at, app_version) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        migration.id,
                        migration.version,
                        migration.checksum,
                        datetime.now(UTC).isoformat(),
                        self._app_version,
                    ),
                )
        except PersistenceError as exc:
            raise PersistenceMigrationError(
                f"Migração {migration.id} falhou e foi revertida: {exc}"
            ) from exc
        _LOGGER.info("Migração aplicada: %s", migration.id)


def _split_sql_statements(sql: str) -> list[str]:
    """Divide um script SQL em comandos completos respeitando literais/triggers."""
    comandos: list[str] = []
    buffer = ""
    for caractere in sql:
        buffer += caractere
        if caractere == ";" and sqlite3.complete_statement(buffer):
            comando = buffer.strip()
            if comando and comando != ";":
                comandos.append(comando)
            buffer = ""
    restante = buffer.strip()
    if restante:
        comandos.append(restante)
    return comandos


__all__ = ["Migration", "MigrationRunner"]
