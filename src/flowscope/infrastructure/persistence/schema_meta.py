"""Leitura segura dos metadados de schema do banco local."""

from __future__ import annotations

import sqlite3

#: Nome da tabela de controle das migrações de schema.
TABELA_MIGRATIONS = "schema_migrations"

#: Nome da tabela de controle das execuções de importação.
TABELA_IMPORT_RUNS = "import_runs"


def table_exists(connection: sqlite3.Connection, table: str) -> bool:
    """Indica se uma tabela existe no schema da conexão."""
    linha = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone()
    return linha is not None


def read_schema_version(connection: sqlite3.Connection) -> int:
    """Retorna a maior versão de migração aplicada, ou ``0`` sem tabela."""
    if not table_exists(connection, TABELA_MIGRATIONS):
        return 0
    linha = connection.execute(
        f"SELECT COALESCE(MAX(version), 0) FROM {TABELA_MIGRATIONS}"
    ).fetchone()
    return int(linha[0]) if linha is not None else 0


__all__ = [
    "TABELA_IMPORT_RUNS",
    "TABELA_MIGRATIONS",
    "read_schema_version",
    "table_exists",
]
