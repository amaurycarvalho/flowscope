"""Restauração atômica e validada de backups SQLite."""

from __future__ import annotations

import logging
import os
import shutil
import sqlite3
import time
import uuid
from pathlib import Path

from flowscope.infrastructure.action_lock import ActionLock, OperacaoEmAndamento
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceRestoreError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.schema_meta import read_schema_version

_LOGGER = logging.getLogger("flowscope")

#: Tempo padrão de espera por exclusividade na restauração, em segundos.
ESPERA_RESTAURACAO_PADRAO = 1.0


def restore_backup(
    manager: DatabaseManager,
    paths: DataPaths,
    backup_path: Path,
    *,
    expected_schema_version: int | None = None,
    restore_lock_timeout: float = ESPERA_RESTAURACAO_PADRAO,
    restore_wait_seconds: float = ESPERA_RESTAURACAO_PADRAO,
) -> None:
    """Restaura um backup validado sob exclusividade de escrita."""
    candidato = Path(backup_path)
    _validate_candidate(manager, candidato, expected_schema_version)
    lock = ActionLock(
        manager.db_path.with_name(f"{manager.db_path.name}.restore.lock")
    )
    try:
        lock.adquirir(esperar=restore_lock_timeout)
    except OperacaoEmAndamento as exc:
        _LOGGER.error("Restauração bloqueada por operação concorrente")
        raise PersistenceRestoreError(
            "Outra restauração está em andamento"
        ) from exc
    temporario: Path | None = None
    try:
        temporario = _copy_candidate_for_restore(paths, candidato)
        _wait_for_exclusive_write(manager, restore_wait_seconds)
        _replace_database(manager.db_path, temporario)
        temporario = None
        _LOGGER.info("Backup restaurado de %s", candidato)
    except Exception as exc:
        _LOGGER.error("Restauração falhou: %s", type(exc).__name__)
        raise
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)
        lock.liberar()


def _validate_candidate(
    manager: DatabaseManager,
    candidato: Path,
    expected_schema_version: int | None,
) -> None:
    """Valida integridade e compatibilidade de schema do backup candidato."""
    if not candidato.is_file():
        raise PersistenceRestoreError(
            f"Backup inexistente para restauração: {candidato}"
        )
    try:
        with manager.open_isolated(candidato) as connection:
            _check_candidate_integrity(connection)
            versao = read_schema_version(connection)
    except (PersistenceError, sqlite3.Error) as exc:
        _LOGGER.error("Restauração recusou backup inválido: %s", type(exc).__name__)
        raise PersistenceRestoreError(
            f"Backup inválido ou corrompido: {exc}"
        ) from exc
    maximo = _max_schema_version(manager, expected_schema_version)
    if maximo is not None and versao > maximo:
        _LOGGER.error("Restauração recusou backup incompatível")
        raise PersistenceRestoreError(
            f"Backup incompatível: schema {versao} > {maximo}"
        )


def _max_schema_version(
    manager: DatabaseManager, expected_schema_version: int | None
) -> int | None:
    """Retorna a versão máxima aceita, lida do banco atual quando necessário."""
    if expected_schema_version is not None:
        return expected_schema_version
    if not manager.db_path.exists():
        return None
    try:
        with manager.connection() as connection:
            return read_schema_version(connection)
    except PersistenceError:
        return None


def _copy_candidate_for_restore(paths: DataPaths, candidato: Path) -> Path:
    """Copia o candidato validado para temporário no diretório do banco."""
    paths.data_dir.mkdir(parents=True, exist_ok=True)
    temporario = paths.data_dir / f".restore-{uuid.uuid4().hex}.db"
    shutil.copyfile(candidato, temporario)
    _fsync_file(temporario)
    return temporario


def _wait_for_exclusive_write(
    manager: DatabaseManager, restore_wait_seconds: float
) -> None:
    """Aguarda exclusividade de escrita até o limite configurado."""
    prazo = time.monotonic() + max(restore_wait_seconds, 0.0)
    while True:
        if _try_exclusive_write(manager):
            return
        if time.monotonic() >= prazo:
            raise PersistenceRestoreError(
                "Escrita concorrente impediu exclusividade para restauração"
            )
        time.sleep(0.05)


def _try_exclusive_write(manager: DatabaseManager) -> bool:
    """Tenta obter uma transação ``BEGIN EXCLUSIVE`` no banco atual."""
    try:
        with manager.connection() as connection:
            connection.execute("PRAGMA busy_timeout = 50")
            connection.execute("BEGIN EXCLUSIVE")
            connection.execute("ROLLBACK")
        return True
    except (PersistenceError, sqlite3.Error):
        return False


def _replace_database(destino: Path, temporario: Path) -> None:
    """Remove sidecars antigos e substitui o banco atomicamente."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    for sufixo in ("-wal", "-shm"):
        Path(f"{destino}{sufixo}").unlink(missing_ok=True)
    os.replace(temporario, destino)


def _check_candidate_integrity(connection: sqlite3.Connection) -> None:
    """Verifica integridade e chaves estrangeiras em conexão isolada."""
    linhas = connection.execute("PRAGMA integrity_check").fetchall()
    if not linhas or any(str(linha[0]) != "ok" for linha in linhas):
        raise PersistenceValidationError(
            "Backup reprovado na verificação de integridade"
        )
    violacoes = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violacoes:
        raise PersistenceValidationError(
            "Backup possui violações de chave estrangeira"
        )


def _fsync_file(path: Path) -> None:
    """Força a persistência do arquivo em disco antes da promoção."""
    with path.open("rb") as arquivo:
        os.fsync(arquivo.fileno())


__all__ = ["ESPERA_RESTAURACAO_PADRAO", "restore_backup"]
