"""Utilitários de SQL parametrizado e allowlist de identificadores dinâmicos.

Valores externos sempre trafegam como parâmetros (``?``). Nomes dinâmicos de
tabela, coluna ou ordenação só são aceitos quando constam de uma allowlist
explícita; nenhuma superfície da aplicação expõe execução de SQL livre.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from flowscope.infrastructure.persistence.errors import PersistenceValidationError

_IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class IdentifierAllowlist:
    """Allowlist explícita para identificadores SQL dinâmicos."""

    def __init__(self: IdentifierAllowlist, allowed: Iterable[str]) -> None:
        """Registra os identificadores permitidos já validados sintaticamente."""
        self._allowed = frozenset(allowed)
        for nome in self._allowed:
            if not isinstance(nome, str) or not _IDENTIFICADOR.fullmatch(nome):
                raise PersistenceValidationError(
                    f"Identificador inválido na allowlist: {nome!r}"
                )

    def resolve(self: IdentifierAllowlist, requested: str) -> str:
        """Devolve o identificador quando permitido; rejeita fora da allowlist."""
        if not isinstance(requested, str) or requested not in self._allowed:
            raise PersistenceValidationError(
                f"Identificador não permitido pela allowlist: {requested!r}"
            )
        return requested


def resolve_identifier(requested: str, allowed: Iterable[str]) -> str:
    """Atalho funcional para resolver um identificador em allowlist explícita."""
    return IdentifierAllowlist(allowed).resolve(requested)


def execute(
    connection: sqlite3.Connection,
    sql: str,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> sqlite3.Cursor:
    """Executa uma instrução estática com parâmetros, nunca concatenando valores."""
    if not isinstance(sql, str) or not sql.strip():
        raise PersistenceValidationError("Instrução SQL vazia")
    if params is None:
        return connection.execute(sql)
    return connection.execute(sql, params)


def fetch_all(
    connection: sqlite3.Connection,
    sql: str,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> list[tuple[Any, ...]]:
    """Executa uma consulta parametrizada e retorna todas as linhas."""
    return list(execute(connection, sql, params).fetchall())


def fetch_one(
    connection: sqlite3.Connection,
    sql: str,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> tuple[Any, ...] | None:
    """Executa uma consulta parametrizada e retorna a primeira linha."""
    return execute(connection, sql, params).fetchone()


def executemany(
    connection: sqlite3.Connection,
    sql: str,
    params_list: Iterable[Sequence[Any] | Mapping[str, Any]],
) -> sqlite3.Cursor:
    """Executa uma instrução parametrizada em lote."""
    if not isinstance(sql, str) or not sql.strip():
        raise PersistenceValidationError("Instrução SQL vazia")
    return connection.executemany(sql, params_list)


__all__ = [
    "IdentifierAllowlist",
    "execute",
    "executemany",
    "fetch_all",
    "fetch_one",
    "resolve_identifier",
]
