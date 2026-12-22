"""Migrações de schema da fundação de persistência local.

A versão do schema é independente de versões de parser, algoritmo e perfil.
Estas migrações criam apenas tabelas de infraestrutura; nenhuma tabela de
domínio é adicionada nesta etapa.
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.migrations.runner import Migration

MIGRATION_IMPORT_CONTROL = Migration(
    id="0001_import_control",
    version=1,
    description="Cria tabelas de controle import_runs e import_items",
    sql="""
CREATE TABLE import_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    data_type TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT,
    status TEXT NOT NULL,
    records_read INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    records_updated INTEGER NOT NULL DEFAULT 0,
    records_ignored INTEGER NOT NULL DEFAULT 0,
    records_inconsistent INTEGER NOT NULL DEFAULT 0,
    checkpoint TEXT,
    inconsistencies_json TEXT NOT NULL DEFAULT '[]',
    error_message TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    app_version TEXT NOT NULL
);
CREATE TABLE import_items (
    domain TEXT NOT NULL,
    dataset TEXT NOT NULL,
    natural_key TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    run_id INTEGER,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (domain, dataset, natural_key),
    FOREIGN KEY (run_id) REFERENCES import_runs(id) ON DELETE SET NULL
);
""",
)

MIGRATION_CUTOVER_STATE = Migration(
    id="0002_cutover_state",
    version=2,
    description="Cria estado explícito de cutover por domínio",
    sql="""
CREATE TABLE cutover_state (
    domain TEXT PRIMARY KEY,
    legacy_source TEXT NOT NULL,
    active_source TEXT NOT NULL DEFAULT 'legacy',
    equivalence_validated INTEGER NOT NULL DEFAULT 0,
    backup_path TEXT,
    updated_at TEXT NOT NULL
);
""",
)


def default_migrations() -> tuple[Migration, ...]:
    """Retorna a lista ordenada e determinística de migrações da fundação."""
    return (MIGRATION_IMPORT_CONTROL, MIGRATION_CUTOVER_STATE)


__all__ = [
    "MIGRATION_CUTOVER_STATE",
    "MIGRATION_IMPORT_CONTROL",
    "default_migrations",
]
