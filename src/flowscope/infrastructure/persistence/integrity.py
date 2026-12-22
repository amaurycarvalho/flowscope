"""Verificação de integridade estrutural e relacional do banco local."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from flowscope.application.persistence_ports import IntegrityReport
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError

_LOGGER = logging.getLogger("flowscope")


class IntegrityChecker:
    """Implementa a porta de integridade sobre o banco principal ou um arquivo."""

    def __init__(self: IntegrityChecker, manager: DatabaseManager) -> None:
        """Recebe o gerenciador central de conexões."""
        self._manager = manager

    def check(self: IntegrityChecker) -> IntegrityReport:
        """Verifica integridade e chaves estrangeiras do banco principal."""
        try:
            with self._manager.connection() as connection:
                return _check_connection(connection)
        except PersistenceError as exc:
            _LOGGER.warning("Falha ao verificar integridade do banco: %s", exc)
            return IntegrityReport(ok=False, messages=(str(exc),))

    def check_file(self: IntegrityChecker, path: Path | str) -> IntegrityReport:
        """Verifica integridade de um arquivo candidato em conexão isolada."""
        try:
            with self._manager.open_isolated(path) as connection:
                return _check_connection(connection)
        except PersistenceError as exc:
            _LOGGER.warning(
                "Falha ao verificar integridade de arquivo SQLite: %s", exc
            )
            return IntegrityReport(ok=False, messages=(str(exc),))


def _check_connection(connection: sqlite3.Connection) -> IntegrityReport:
    """Executa ``integrity_check`` e ``foreign_key_check`` na conexão."""
    linhas = connection.execute("PRAGMA integrity_check").fetchall()
    mensagens = tuple(str(linha[0]) for linha in linhas)
    integro = bool(mensagens) and all(msg == "ok" for msg in mensagens)
    violacoes = tuple(
        f"tabela={linha[0]} origem={linha[1]} pai={linha[2]} fk={linha[3]}"
        for linha in connection.execute("PRAGMA foreign_key_check").fetchall()
    )
    if not integro and not mensagens:
        mensagens = ("Resultado vazio de integridade",)
    if not integro:
        _LOGGER.warning(
            "Integridade detectou problemas: %s", "; ".join(mensagens)
        )
    if violacoes:
        _LOGGER.warning(
            "Violações de chave estrangeira detectadas: %d", len(violacoes)
        )
    return IntegrityReport(
        ok=integro and not violacoes,
        messages=mensagens,
        foreign_key_violations=violacoes,
    )


__all__ = ["IntegrityChecker"]
