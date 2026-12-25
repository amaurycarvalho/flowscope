"""Diagnóstico em runtime das capacidades e configurações do SQLite."""

from __future__ import annotations

import logging
import platform
import sqlite3

from flowscope.application.persistence_ports import PersistenceDiagnosticsSnapshot
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.schema_meta import read_schema_version
from flowscope.infrastructure.persistence.security import apply_security_config

_LOGGER = logging.getLogger("flowscope")

#: Mapeamento de capacidades compiladas relevantes para opções de compilação.
_CAPACIDADES: dict[str, tuple[str, ...]] = {
    "fts3": ("ENABLE_FTS3",),
    "fts4": ("ENABLE_FTS4",),
    "fts5": ("ENABLE_FTS5",),
    "rtree": ("ENABLE_RTREE",),
    "soundex": ("SOUNDEX", "ENABLE_SOUNDEX"),
    "dbstat": ("ENABLE_DBSTAT_VTAB",),
    "math_functions": ("ENABLE_MATH_FUNCTIONS",),
    "stat4": ("ENABLE_STAT4",),
}


class PersistenceDiagnostics:
    """Captura snapshot das opções efetivas sem bloquear por versão."""

    def __init__(
        self: PersistenceDiagnostics,
        manager: DatabaseManager,
        *,
        sqlite_module: object = sqlite3,
        app_version: str = "unknown",
    ) -> None:
        """Recebe o gerenciador central e o módulo SQLite usado na inspeção."""
        self._manager = manager
        self._sqlite_module = sqlite_module
        self._app_version = app_version

    def snapshot(self: PersistenceDiagnostics) -> PersistenceDiagnosticsSnapshot:
        """Coleta versões, DBCONFIG, limites, extensões e capacidades."""
        with self._manager.connection() as connection:
            resultado = apply_security_config(
                connection, sqlite_module=self._sqlite_module
            )
            capacidades = detect_compiled_capabilities(connection)
            schema_version = read_schema_version(connection)
            parametros = _read_effective_pragmas(connection)
        return PersistenceDiagnosticsSnapshot(
            sqlite_version=sqlite3.sqlite_version,
            python_version=platform.python_version(),
            dbconfig=resultado.dbconfig,
            limits=resultado.limits,
            extension_loading_enabled=resultado.extension_loading_enabled,
            capabilities=capacidades,
            unavailable=resultado.unavailable,
            database_path=str(self._manager.db_path),
            schema_version=schema_version,
            app_version=self._app_version,
            page_size=int(parametros["page_size"]),
            journal_mode=str(parametros["journal_mode"]),
            wal_autocheckpoint=int(parametros["wal_autocheckpoint"]),
            journal_size_limit=int(parametros["journal_size_limit"]),
        )

    def log_startup(
        self: PersistenceDiagnostics,
        snapshot: PersistenceDiagnosticsSnapshot | None = None,
        *,
        logger: logging.Logger | None = None,
    ) -> PersistenceDiagnosticsSnapshot:
        """Registra o diagnóstico de arranque sem bloquear a execução."""
        atual = snapshot or self.snapshot()
        destino = logger or _LOGGER
        destino.info(
            "Persistência SQLite | versão=%s | python=%s | extensão=%s | "
            "indisponíveis=%s | capacidades=%s",
            atual.sqlite_version,
            atual.python_version,
            "habilitada" if atual.extension_loading_enabled else "desabilitada",
            ",".join(atual.unavailable) or "nenhuma",
            ",".join(
                nome for nome, presente in atual.capabilities.items() if presente
            )
            or "nenhuma",
        )
        return atual


def _read_effective_pragmas(
    connection: sqlite3.Connection,
) -> dict[str, object]:
    """Lê PRAGMAs efetivos de página, WAL e limite do journal."""
    page_size = connection.execute("PRAGMA page_size").fetchone()
    journal_mode = connection.execute("PRAGMA journal_mode").fetchone()
    wal_autocheckpoint = connection.execute(
        "PRAGMA wal_autocheckpoint"
    ).fetchone()
    journal_size_limit = connection.execute(
        "PRAGMA journal_size_limit"
    ).fetchone()
    return {
        "page_size": int(page_size[0]) if page_size else 0,
        "journal_mode": str(journal_mode[0]) if journal_mode else "",
        "wal_autocheckpoint": (
            int(wal_autocheckpoint[0]) if wal_autocheckpoint else 0
        ),
        "journal_size_limit": (
            int(journal_size_limit[0]) if journal_size_limit else 0
        ),
    }


def detect_compiled_capabilities(
    connection: sqlite3.Connection,
) -> dict[str, bool]:
    """Detecta módulos opcionais compilados via ``PRAGMA compile_options``."""
    opcoes = {
        str(linha[0]).upper()
        for linha in connection.execute("PRAGMA compile_options").fetchall()
    }
    return {
        nome: any(opcao in opcoes for opcao in candidatas)
        for nome, candidatas in _CAPACIDADES.items()
    }


__all__ = [
    "PersistenceDiagnostics",
    "detect_compiled_capabilities",
]
