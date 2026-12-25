"""Fundação local de persistência SQLite do FlowScope.

Reúne resolução de caminhos, conexão e transações, segurança, migrações,
backup/restauração, decimais, importação legada e diagnóstico.
"""

from flowscope.infrastructure.persistence.backup import BackupService
from flowscope.infrastructure.persistence.bootstrap import (
    PersistenceRuntime,
    initialize_persistence,
)
from flowscope.infrastructure.persistence.cutover import (
    CutoverService,
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
    DecimalFieldSpec,
    DecimalInventory,
    DecimalStrategy,
)
from flowscope.infrastructure.persistence.diagnostics import (
    PersistenceDiagnostics,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceBackupError,
    PersistenceConnectionError,
    PersistenceCutoverError,
    PersistenceDecimalError,
    PersistenceError,
    PersistenceImportError,
    PersistenceIntegrityError,
    PersistenceMigrationError,
    PersistenceRestoreError,
    PersistenceSecurityError,
    PersistenceTransactionError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportBatch,
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.migrations import (
    Migration,
    MigrationRunner,
    default_migrations,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.validation import (
    validate_external_record,
    validate_sqlite_candidate,
)

__all__ = [
    "BackupService",
    "CutoverService",
    "DataPaths",
    "DatabaseManager",
    "DecimalCodec",
    "DecimalFieldSpec",
    "DecimalInventory",
    "DecimalStrategy",
    "EquivalenceCheck",
    "EquivalenceReport",
    "ImportBatch",
    "ImportFramework",
    "ImportRecord",
    "IntegrityChecker",
    "Migration",
    "MigrationRunner",
    "PersistenceBackupError",
    "PersistenceConnectionError",
    "PersistenceCutoverError",
    "PersistenceDecimalError",
    "PersistenceDiagnostics",
    "PersistenceError",
    "PersistenceImportError",
    "PersistenceIntegrityError",
    "PersistenceMigrationError",
    "PersistenceRestoreError",
    "PersistenceRuntime",
    "PersistenceSecurityError",
    "PersistenceTransactionError",
    "PersistenceValidationError",
    "default_migrations",
    "initialize_persistence",
    "validate_equivalence",
    "validate_external_record",
    "validate_sqlite_candidate",
]
