"""Endurecimento central da superfície SQLite por conexão.

Toda conexão criada pela fundação recebe as mesmas opções defensivas e limites
de execução antes de qualquer operação. Opções não suportadas pela biblioteca
SQLite efetiva são registradas como indisponíveis, sem bloquear a execução.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field

#: Configurações DBCONFIG desejadas (nome curto -> valor efetivo esperado).
DBCONFIG_ESPERADO: dict[str, bool] = {
    "ENABLE_LOAD_EXTENSION": False,
    "DEFENSIVE": True,
    "TRUSTED_SCHEMA": False,
    "ENABLE_FTS3_TOKENIZER": False,
    "DQS_DDL": False,
    "DQS_DML": False,
}

#: Limites de execução adotados por conexão.
LIMITES_PADRAO: dict[str, int] = {
    "SQL_LENGTH": 1 * 1024 * 1024,
    "LENGTH": 64 * 1024 * 1024,
    "COLUMN": 200,
    "EXPR_DEPTH": 100,
    "COMPOUND_SELECT": 50,
    "ATTACHED": 0,
    "TRIGGER_DEPTH": 50,
    "VARIABLE_NUMBER": 32766,
    "WORKER_THREADS": 0,
}


@dataclass(frozen=True)
class SecurityConfigResult:
    """Resultado efetivo da aplicação da configuração de segurança."""

    dbconfig: dict[str, dict[str, object]] = field(default_factory=dict)
    limits: dict[str, int] = field(default_factory=dict)
    pragmas: dict[str, object] = field(default_factory=dict)
    unavailable: tuple[str, ...] = ()
    extension_loading_enabled: bool = True

    def effective_value(self: SecurityConfigResult, option: str) -> bool | None:
        """Retorna o valor efetivo de uma opção DBCONFIG, ou ``None`` se ausente."""
        entrada = self.dbconfig.get(option)
        if not isinstance(entrada, dict) or not entrada.get("available"):
            return None
        efetivo = entrada.get("effective")
        return bool(efetivo) if efetivo is not None else None


def _dbconfig_code(sqlite_module: object, option: str) -> int | None:
    """Obtém o código numérico da opção DBCONFIG no módulo SQLite efetivo."""
    return getattr(sqlite_module, f"SQLITE_DBCONFIG_{option}", None)


def _limit_code(sqlite_module: object, option: str) -> int | None:
    """Obtém o código numérico do limite no módulo SQLite efetivo."""
    return getattr(sqlite_module, f"SQLITE_LIMIT_{option}", None)


def _apply_dbconfig(
    connection: sqlite3.Connection,
    sqlite_module: object,
    option: str,
    desired: bool,
    unavailable: list[str],
) -> dict[str, object]:
    """Aplica uma opção DBCONFIG e devolve o registro de disponibilidade/valor."""
    code = _dbconfig_code(sqlite_module, option)
    registro: dict[str, object] = {
        "available": code is not None,
        "requested": desired,
        "effective": None,
    }
    if code is None:
        unavailable.append(option)
        return registro
    try:
        connection.setconfig(code, desired)
        registro["effective"] = bool(connection.getconfig(code))
    except (sqlite3.Error, AttributeError, ValueError, TypeError):
        registro["available"] = False
        unavailable.append(option)
    return registro


_PRAGMAS_ESCRITA: dict[tuple[str, bool], str] = {
    ("trusted_schema", True): "PRAGMA trusted_schema = 1",
    ("trusted_schema", False): "PRAGMA trusted_schema = 0",
    ("foreign_keys", True): "PRAGMA foreign_keys = 1",
    ("foreign_keys", False): "PRAGMA foreign_keys = 0",
}

_PRAGMAS_LEITURA: dict[str, str] = {
    "trusted_schema": "PRAGMA trusted_schema",
    "foreign_keys": "PRAGMA foreign_keys",
}


def _apply_pragma(
    connection: sqlite3.Connection, pragma: str, desired: int
) -> object:
    """Aplica um PRAGMA booleano allowlisted e devolve o valor efetivo lido."""
    connection.execute(_PRAGMAS_ESCRITA[(pragma, bool(desired))])
    linha = connection.execute(_PRAGMAS_LEITURA[pragma]).fetchone()
    return linha[0] if linha is not None else None


def _apply_limit(
    connection: sqlite3.Connection,
    sqlite_module: object,
    option: str,
    value: int,
    unavailable: list[str],
) -> int | None:
    """Aplica um limite de execução e confirma o valor efetivo."""
    code = _limit_code(sqlite_module, option)
    if code is None or not hasattr(connection, "setlimit"):
        unavailable.append(f"LIMIT_{option}")
        return None
    try:
        connection.setlimit(code, value)
        return int(connection.getlimit(code))
    except (sqlite3.Error, AttributeError, ValueError, TypeError):
        unavailable.append(f"LIMIT_{option}")
        return None


def apply_security_config(
    connection: sqlite3.Connection,
    *,
    sqlite_module: object = sqlite3,
    limits: Mapping[str, int] | None = None,
) -> SecurityConfigResult:
    """Aplica opções defensivas, PRAGMAs e limites em uma conexão SQLite."""
    unavailable: list[str] = []
    _disable_python_extension_loading(connection, unavailable)
    dbconfig = {
        option: _apply_dbconfig(
            connection, sqlite_module, option, desired, unavailable
        )
        for option, desired in DBCONFIG_ESPERADO.items()
    }
    pragmas = {
        "trusted_schema": _apply_pragma(connection, "trusted_schema", 0),
        "foreign_keys": _apply_pragma(connection, "foreign_keys", 1),
    }
    limites_efetivos: dict[str, int] = {}
    limites = {**LIMITES_PADRAO, **dict(limits or {})}
    for option, value in limites.items():
        efetivo = _apply_limit(
            connection, sqlite_module, option, int(value), unavailable
        )
        if efetivo is not None:
            limites_efetivos[option] = efetivo
    efetivo_extensao = dbconfig["ENABLE_LOAD_EXTENSION"].get("effective")
    return SecurityConfigResult(
        dbconfig=dbconfig,
        limits=limites_efetivos,
        pragmas=pragmas,
        unavailable=tuple(dict.fromkeys(unavailable)),
        extension_loading_enabled=bool(efetivo_extensao),
    )


def _disable_python_extension_loading(
    connection: sqlite3.Connection, unavailable: list[str]
) -> None:
    """Desabilita o carregamento de extensões pela API Python da conexão."""
    desabilitar = getattr(connection, "enable_load_extension", None)
    if desabilitar is None:
        unavailable.append("enable_load_extension")
        return
    try:
        desabilitar(False)
    except (sqlite3.Error, AttributeError, TypeError):
        unavailable.append("enable_load_extension")


def config_is_effective(
    result: SecurityConfigResult, *, sqlite_module: object = sqlite3
) -> bool:
    """Indica se todas as configurações disponíveis ficaram com o valor desejado."""
    for option, desejado in DBCONFIG_ESPERADO.items():
        registro = result.dbconfig.get(option, {})
        if not registro.get("available"):
            continue
        if bool(registro.get("effective")) != desejado:
            return False
    if result.pragmas.get("trusted_schema") not in (0, False):
        return False
    if result.pragmas.get("foreign_keys") not in (1, True):
        return False
    return result.extension_loading_enabled is False


__all__ = [
    "DBCONFIG_ESPERADO",
    "LIMITES_PADRAO",
    "SecurityConfigResult",
    "apply_security_config",
    "config_is_effective",
]
