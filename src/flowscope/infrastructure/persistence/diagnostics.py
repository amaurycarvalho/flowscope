"""Diagnóstico em runtime das capacidades e configurações do SQLite."""

from __future__ import annotations

import logging
import platform
import sqlite3

from flowscope.application.persistence_ports import PersistenceDiagnosticsSnapshot
from flowscope.infrastructure.persistence.database import DatabaseManager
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
    ) -> None:
        """Recebe o gerenciador central e o módulo SQLite usado na inspeção."""
        self._manager = manager
        self._sqlite_module = sqlite_module

    def snapshot(self: PersistenceDiagnostics) -> PersistenceDiagnosticsSnapshot:
        """Coleta versões, DBCONFIG, limites, extensões e capacidades."""
        with self._manager.connection() as connection:
            resultado = apply_security_config(
                connection, sqlite_module=self._sqlite_module
            )
            capacidades = detect_compiled_capabilities(connection)
        return PersistenceDiagnosticsSnapshot(
            sqlite_version=sqlite3.sqlite_version,
            python_version=platform.python_version(),
            dbconfig=resultado.dbconfig,
            limits=resultado.limits,
            extension_loading_enabled=resultado.extension_loading_enabled,
            capabilities=capacidades,
            unavailable=resultado.unavailable,
            database_path=str(self._manager.db_path),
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
