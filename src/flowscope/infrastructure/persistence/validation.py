"""Validadores reutilizáveis para entradas externas antes da persistência.

Os validadores verificam estrutura, tipos, campos obrigatórios, datas,
decimais e tamanhos máximos. Arquivos SQLite de terceiros/backups são
validados em conexão isolada e somente leitura antes de qualquer uso.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping
from datetime import date, datetime

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import coerce_decimal
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.schema_meta import (
    TABELA_MIGRATIONS,
    read_schema_version,
    table_exists,
)

#: Tamanho máximo padrão de um registro serializado, em bytes.
MAX_RECORD_BYTES = 1 * 1024 * 1024


def validate_mapping(
    value: object, *, context: str = "registro"
) -> Mapping[str, object]:
    """Garante que a entrada seja um mapeamento (estrutura externa)."""
    if not isinstance(value, Mapping):
        raise PersistenceValidationError(
            f"{context} deve ser um objeto/mapping, recebido {type(value).__name__}"
        )
    return value


def validate_required_fields(
    record: Mapping[str, object], required: Iterable[str]
) -> None:
    """Exige que todos os campos obrigatórios existam e não sejam ``None``."""
    ausentes = [campo for campo in required if campo not in record or record[campo] is None]
    if ausentes:
        raise PersistenceValidationError(
            "Campos obrigatórios ausentes: " + ", ".join(sorted(ausentes))
        )


def validate_field_types(
    record: Mapping[str, object],
    expected: Mapping[str, type | tuple[type, ...]],
) -> None:
    """Valida os tipos declarados de cada campo presente no registro."""
    for campo, tipo in expected.items():
        if campo not in record or record[campo] is None:
            continue
        valor = record[campo]
        if isinstance(valor, bool) and tipo is int:
            raise PersistenceValidationError(
                f"Campo {campo!r} deve ser {tipo.__name__}, recebido bool"
            )
        if not isinstance(valor, tipo):
            raise PersistenceValidationError(
                f"Tipo inválido para {campo!r}: esperado {tipo}, "
                f"recebido {type(valor).__name__}"
            )


def validate_date_value(value: object, *, field: str = "data") -> date:
    """Valida e normaliza uma data ISO ou objeto ``date``."""
    if isinstance(value, datetime):
        raise PersistenceValidationError(
            f"Campo {field!r} deve ser data, não datetime"
        )
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise PersistenceValidationError(
                f"Data inválida para {field!r}: {value!r}"
            ) from exc
    raise PersistenceValidationError(
        f"Tipo de data inválido para {field!r}: {type(value).__name__}"
    )


def validate_decimal_value(value: object, *, field: str = "valor") -> object:
    """Valida um valor decimal externo reutilizando o conversor central."""
    if isinstance(value, float):
        raise PersistenceValidationError(
            f"Valor decimal para {field!r} não pode ser float"
        )
    try:
        return coerce_decimal(value, field=field)
    except PersistenceDecimalError as exc:
        raise PersistenceValidationError(
            f"Decimal inválido para {field!r}: {value!r}"
        ) from exc


def validate_size(
    value: object,
    *,
    field: str = "valor",
    max_bytes: int = MAX_RECORD_BYTES,
) -> int:
    """Rejeita textos, bytes ou estruturas acima do tamanho máximo permitido."""
    if max_bytes <= 0:
        raise PersistenceValidationError("Limite de tamanho deve ser positivo")
    if isinstance(value, str):
        tamanho = len(value.encode("utf-8"))
    elif isinstance(value, (bytes, bytearray)):
        tamanho = len(value)
    else:
        try:
            serializado = json.dumps(
                value, ensure_ascii=False, default=str
            ).encode("utf-8")
        except (TypeError, ValueError):
            serializado = str(value).encode("utf-8")
        tamanho = len(serializado)
    if tamanho > max_bytes:
        raise PersistenceValidationError(
            f"Campo {field!r} excede o tamanho máximo de {max_bytes} bytes "
            f"({tamanho} bytes)"
        )
    return tamanho


def validate_external_record(
    record: object,
    *,
    required: Iterable[str] = (),
    types: Mapping[str, type | tuple[type, ...]] | None = None,
    dates: Iterable[str] = (),
    decimals: Iterable[str] = (),
    max_sizes: Mapping[str, int] | None = None,
    max_record_bytes: int = MAX_RECORD_BYTES,
) -> dict[str, object]:
    """Valida um registro externo completo antes da persistência."""
    dados = dict(validate_mapping(record))
    validate_required_fields(dados, required)
    if types is not None:
        validate_field_types(dados, types)
    _normalize_record_fields(dados, dates, decimals)
    _validate_record_sizes(dados, max_sizes, max_record_bytes)
    return dados


def _normalize_record_fields(
    dados: dict[str, object],
    dates: Iterable[str],
    decimals: Iterable[str],
) -> None:
    """Normaliza datas e decimais presentes no registro externo."""
    for campo in dates:
        if dados.get(campo) is not None:
            dados[campo] = validate_date_value(dados[campo], field=campo)
    for campo in decimals:
        if dados.get(campo) is not None:
            dados[campo] = validate_decimal_value(dados[campo], field=campo)


def _validate_record_sizes(
    dados: Mapping[str, object],
    max_sizes: Mapping[str, int] | None,
    max_record_bytes: int,
) -> None:
    """Verifica o tamanho do registro e de campos com limite específico."""
    validate_size(dados, field="registro", max_bytes=max_record_bytes)
    for campo, limite in (max_sizes or {}).items():
        if dados.get(campo) is not None:
            validate_size(dados[campo], field=campo, max_bytes=limite)


def validate_sqlite_candidate(
    manager: DatabaseManager,
    path: object,
    *,
    required_tables: Iterable[str] = (TABELA_MIGRATIONS,),
    max_schema_version: int | None = None,
) -> int:
    """Valida um arquivo SQLite externo em conexão isolada e somente leitura.

    Retorna a versão de schema encontrada. Rejeita arquivo corrompido,
    incompatível ou com schema acima do suportado, sem tocar no banco principal.
    """
    if not isinstance(path, (str, bytes)):
        arquivo = str(path)
    else:
        arquivo = path.decode() if isinstance(path, bytes) else path
    try:
        with manager.open_isolated(arquivo) as connection:
            _validate_isolated_connection(
                connection,
                required_tables=required_tables,
                max_schema_version=max_schema_version,
            )
            return read_schema_version(connection)
    except PersistenceValidationError:
        raise
    except sqlite3.Error as exc:
        raise PersistenceValidationError(
            f"Arquivo SQLite externo inválido: {arquivo}"
        ) from exc


def _validate_isolated_connection(
    connection: sqlite3.Connection,
    *,
    required_tables: Iterable[str],
    max_schema_version: int | None,
) -> None:
    """Verifica integridade, tabelas obrigatórias e versão de schema."""
    linhas = connection.execute("PRAGMA integrity_check").fetchall()
    if not linhas or any(str(linha[0]) != "ok" for linha in linhas):
        raise PersistenceValidationError(
            "Arquivo SQLite externo reprovado na verificação de integridade"
        )
    for tabela in required_tables:
        if not table_exists(connection, tabela):
            raise PersistenceValidationError(
                f"Arquivo SQLite externo sem tabela obrigatória: {tabela}"
            )
    versao = read_schema_version(connection)
    if max_schema_version is not None and versao > max_schema_version:
        raise PersistenceValidationError(
            f"Schema SQLite incompatível: versão {versao} > {max_schema_version}"
        )


__all__ = [
    "MAX_RECORD_BYTES",
    "validate_date_value",
    "validate_decimal_value",
    "validate_external_record",
    "validate_field_types",
    "validate_mapping",
    "validate_required_fields",
    "validate_size",
    "validate_sqlite_candidate",
]
