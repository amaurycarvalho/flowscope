"""Gerenciador central de conexões, transações e unidade de trabalho.

Nenhuma conexão SQLite é aberta fora deste módulo. Conexões operacionais
recebem WAL, ``foreign_keys=ON``, ``busy_timeout``, ``synchronous=NORMAL``,
``isolation_level=None`` e toda a configuração de segurança antes do uso.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceTransactionError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.security import (
    SecurityConfigResult,
    apply_security_config,
)
from flowscope.infrastructure.persistence.sql import execute as execute_sql

#: Timeout padrão de bloqueio do SQLite, em milissegundos.
BUSY_TIMEOUT_PADRAO_MS = 5000

#: Tentativas padrão para iniciar uma transação de escrita bloqueada.
RETRIES_PADRAO = 3

#: Espera base entre tentativas de início de transação, em segundos.
BACKOFF_PADRAO = 0.05

#: Páginas de WAL antes do checkpoint automático.
WAL_AUTOCHECKPOINT_PADRAO = 1000

#: Limite máximo do arquivo WAL após checkpoint, em bytes.
JOURNAL_SIZE_LIMIT_PADRAO = 64 * 1024 * 1024


def _is_busy_error(exc: BaseException) -> bool:
    """Identifica erros de contenção/bloqueio do SQLite."""
    codigo = getattr(exc, "sqlite_errorcode", None)
    busy_codes = {
        value
        for name in ("SQLITE_BUSY", "SQLITE_LOCKED")
        if (value := getattr(sqlite3, name, None)) is not None
    }
    if codigo is not None:
        base_code = codigo & 0xFF
        if codigo in busy_codes or base_code in busy_codes:
            return True
    texto = str(exc).lower()
    return "database is locked" in texto or "database is busy" in texto


def _translate_sqlite_error(exc: sqlite3.Error) -> PersistenceError:
    """Traduz uma exceção do driver para a hierarquia de persistência."""
    if _is_busy_error(exc):
        return PersistenceTransactionError(f"Banco ocupado: {exc}")
    if isinstance(exc, sqlite3.IntegrityError):
        return PersistenceError(f"Restrição de integridade violada: {exc}")
    if isinstance(exc, sqlite3.DatabaseError):
        return PersistenceError(f"Falha do banco SQLite: {exc}")
    return PersistenceError(f"Falha SQLite: {exc}")


class DatabaseManager:
    """Fábrica central e única de conexões SQLite da aplicação."""

    def __init__(
        self: DatabaseManager,
        db_path: Path | str,
        *,
        busy_timeout_ms: int = BUSY_TIMEOUT_PADRAO_MS,
        limits: Mapping[str, int] | None = None,
        retries: int = RETRIES_PADRAO,
        retry_backoff: float = BACKOFF_PADRAO,
        sleep: Callable[[float], None] = time.sleep,
        sqlite_module: object = sqlite3,
        wal_autocheckpoint: int = WAL_AUTOCHECKPOINT_PADRAO,
        journal_size_limit: int = JOURNAL_SIZE_LIMIT_PADRAO,
    ) -> None:
        """Configura o caminho do banco e os parâmetros operacionais internos."""
        self._db_path = Path(db_path)
        self._busy_timeout_ms = max(int(busy_timeout_ms), 0)
        self._limits = dict(limits) if limits is not None else None
        self._wal_autocheckpoint = max(int(wal_autocheckpoint), 1)
        self._journal_size_limit = max(int(journal_size_limit), 0)
        self._retries = max(int(retries), 0)
        self._retry_backoff = max(float(retry_backoff), 0.0)
        self._sleep = sleep
        self._sqlite_module = sqlite_module

    @property
    def db_path(self: DatabaseManager) -> Path:
        """Caminho do banco principal gerenciado por esta instância."""
        return self._db_path

    @property
    def busy_timeout_ms(self: DatabaseManager) -> int:
        """Timeout de bloqueio configurado em milissegundos."""
        return self._busy_timeout_ms

    def _open_main(self: DatabaseManager) -> sqlite3.Connection:
        """Abre e configura uma conexão operacional para o banco principal."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            connection = sqlite3.connect(
                str(self._db_path),
                isolation_level=None,
                timeout=self._busy_timeout_ms / 1000.0,
                check_same_thread=True,
            )
            self._configure_operational(connection)
            return connection
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc

    def _configure_operational(
        self: DatabaseManager, connection: sqlite3.Connection
    ) -> SecurityConfigResult:
        """Aplica PRAGMAs operacionais e a configuração de segurança central."""
        result = apply_security_config(
            connection,
            sqlite_module=self._sqlite_module,
            limits=self._limits,
        )
        execute_sql(connection, f"PRAGMA busy_timeout = {self._busy_timeout_ms}")
        self._ensure_wal_mode(connection)
        connection.execute("PRAGMA synchronous = NORMAL")
        execute_sql(
            connection,
            f"PRAGMA wal_autocheckpoint = {self._wal_autocheckpoint}",
        )
        execute_sql(
            connection,
            f"PRAGMA journal_size_limit = {self._journal_size_limit}",
        )
        return result

    def _ensure_wal_mode(self: DatabaseManager, connection: sqlite3.Connection) -> None:
        """Ativa WAL com retry limitado para abertura concorrente do banco."""
        ultimo: sqlite3.Error | None = None
        for tentativa in range(self._retries + 1):
            try:
                connection.execute("PRAGMA journal_mode = WAL")
                return
            except sqlite3.Error as exc:
                ultimo = exc
                if not _is_busy_error(exc) or tentativa >= self._retries:
                    break
                if self._wal_mode_effective(connection):
                    return
                espera = self._retry_backoff * (tentativa + 1)
                if espera > 0:
                    self._sleep(espera)
        if ultimo is not None:
            raise _translate_sqlite_error(ultimo) from ultimo

    @staticmethod
    def _wal_mode_effective(connection: sqlite3.Connection) -> bool:
        """Indica se a conexão já observa o modo WAL ativo."""
        try:
            linha = connection.execute("PRAGMA journal_mode").fetchone()
        except sqlite3.Error:
            return False
        return linha is not None and str(linha[0]).lower() == "wal"

    @contextmanager
    def connection(self: DatabaseManager) -> Iterator[sqlite3.Connection]:
        """Fornece uma conexão configurada, fechando-a ao final do bloco."""
        connection = self._open_main()
        try:
            yield connection
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc
        finally:
            connection.close()

    @contextmanager
    def open_auxiliary(self: DatabaseManager, path: Path | str) -> Iterator[sqlite3.Connection]:
        """Abre uma conexão auxiliar configurada para backup/ferramentas."""
        arquivo = Path(path)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        try:
            connection = sqlite3.connect(
                str(arquivo),
                isolation_level=None,
                timeout=self._busy_timeout_ms / 1000.0,
                check_same_thread=True,
            )
            apply_security_config(
                connection,
                sqlite_module=self._sqlite_module,
                limits=self._limits,
            )
            execute_sql(connection, f"PRAGMA busy_timeout = {self._busy_timeout_ms}")
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc
        try:
            yield connection
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc
        finally:
            connection.close()

    @contextmanager
    def open_isolated(self: DatabaseManager, path: Path | str) -> Iterator[sqlite3.Connection]:
        """Abre um arquivo SQLite externo somente leitura para validação isolada."""
        arquivo = Path(path)
        if not arquivo.is_file():
            raise PersistenceValidationError(
                f"Arquivo SQLite externo inexistente: {arquivo}"
            )
        uri = f"{arquivo.resolve().as_uri()}?mode=ro&immutable=1"
        try:
            connection = sqlite3.connect(
                uri,
                uri=True,
                isolation_level=None,
                timeout=self._busy_timeout_ms / 1000.0,
                check_same_thread=True,
            )
            apply_security_config(
                connection,
                sqlite_module=self._sqlite_module,
                limits=self._limits,
            )
            connection.execute("PRAGMA query_only = ON")
        except sqlite3.Error as exc:
            raise PersistenceValidationError(
                f"Arquivo SQLite externo inválido ou ilegível: {arquivo}"
            ) from exc
        try:
            yield connection
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc
        finally:
            connection.close()

    def unit_of_work(self: DatabaseManager) -> UnitOfWork:
        """Cria uma unidade de trabalho com conexão própria."""
        return UnitOfWork(self)

    @contextmanager
    def write_transaction(self: DatabaseManager) -> Iterator[sqlite3.Connection]:
        """Executa uma transação explícita de escrita com commit/rollback."""
        with self.unit_of_work() as unidade:
            try:
                unidade.begin_write()
                yield unidade.connection
            except sqlite3.Error as exc:
                raise _translate_sqlite_error(exc) from exc
            unidade.commit()

    def _begin_immediate(self: DatabaseManager, connection: sqlite3.Connection) -> None:
        """Inicia ``BEGIN IMMEDIATE`` com retry limitado apenas no início."""
        ultimo: sqlite3.Error | None = None
        for tentativa in range(self._retries + 1):
            try:
                connection.execute("BEGIN IMMEDIATE")
                return
            except sqlite3.Error as exc:
                ultimo = exc
                if not _is_busy_error(exc) or tentativa >= self._retries:
                    break
                espera = self._retry_backoff * (tentativa + 1)
                if espera > 0:
                    self._sleep(espera)
        if ultimo is not None:
            raise _translate_sqlite_error(ultimo) from ultimo


class UnitOfWork:
    """Unidade de trabalho transacional controlada pela aplicação."""

    def __init__(self: UnitOfWork, manager: DatabaseManager) -> None:
        """Associa a unidade ao gerenciador central de conexões."""
        self._manager = manager
        self._connection: sqlite3.Connection | None = None
        self._active = False

    @property
    def connection(self: UnitOfWork) -> sqlite3.Connection:
        """Conexão da unidade de trabalho, disponível apenas dentro do bloco."""
        if self._connection is None:
            raise PersistenceTransactionError(
                "Unidade de trabalho não foi aberta"
            )
        return self._connection

    @property
    def active(self: UnitOfWork) -> bool:
        """Indica se há uma transação explícita em andamento."""
        return self._active

    def __enter__(self: UnitOfWork) -> UnitOfWork:  # noqa: PYI034
        """Abre a conexão exclusiva desta unidade de trabalho."""
        if self._connection is not None:
            return self
        self._connection = self._manager._open_main()
        return self

    def __exit__(
        self: UnitOfWork,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        """Reversa transação aberta e fecha a conexão da unidade."""
        try:
            if self._active:
                self.rollback()
        finally:
            if self._connection is not None:
                self._connection.close()
                self._connection = None

    def begin_write(self: UnitOfWork) -> None:
        """Inicia uma transação explícita de escrita."""
        if self._active:
            raise PersistenceTransactionError("Transação já iniciada")
        self._manager._begin_immediate(self.connection)
        self._active = True

    def commit(self: UnitOfWork) -> None:
        """Confirma a transação corrente."""
        if not self._active:
            raise PersistenceTransactionError("Nenhuma transação ativa para commit")
        try:
            self.connection.execute("COMMIT")
        except sqlite3.Error as exc:
            raise _translate_sqlite_error(exc) from exc
        self._active = False

    def rollback(self: UnitOfWork) -> None:
        """Desfaz a transação corrente."""
        if not self._active:
            raise PersistenceTransactionError("Nenhuma transação ativa para rollback")
        try:
            self.connection.execute("ROLLBACK")
        except sqlite3.Error as exc:
            if not _is_busy_error(exc):
                raise _translate_sqlite_error(exc) from exc
        finally:
            self._active = False


__all__ = [
    "BACKOFF_PADRAO",
    "BUSY_TIMEOUT_PADRAO_MS",
    "JOURNAL_SIZE_LIMIT_PADRAO",
    "RETRIES_PADRAO",
    "WAL_AUTOCHECKPOINT_PADRAO",
    "DatabaseManager",
    "UnitOfWork",
]
