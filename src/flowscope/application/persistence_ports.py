"""Portas base de persistência da camada de aplicação.

A fundação não define repositório CRUD genérico. Cada domínio futuro declara
suas próprias portas orientadas ao domínio (ex.: ``TradeRepository`` com
``listar_sessoes``/``salvar_sessao``), enquanto esta camada oferece os
contratos transversais de unidade de trabalho, backup, integridade e
diagnóstico.

Convenções de repositório:

- A aplicação controla o escopo transacional via :class:`UnitOfWorkPort`; o
  repositório apenas executa operações na unidade de trabalho recebida.
- Operações compostas confirmam ou desfazem juntas no fim da unidade.
- Valores externos são sempre parametrizados e convertidos pelo componente
  central de decimais.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Protocol, Self, runtime_checkable


@dataclass(frozen=True)
class BackupInfo:
    """Metadados de um backup verificado e promovido."""

    path: Path
    created_at: datetime
    size_bytes: int
    schema_version: int
    sha256: str


@dataclass(frozen=True)
class IntegrityReport:
    """Resultado compreensível da verificação de integridade."""

    ok: bool
    messages: tuple[str, ...] = ()
    foreign_key_violations: tuple[str, ...] = ()

    @property
    def has_errors(self: IntegrityReport) -> bool:
        """Indica se a verificação detectou algum problema."""
        return not self.ok or bool(self.foreign_key_violations)


@dataclass(frozen=True)
class PersistenceDiagnosticsSnapshot:
    """Snapshot de runtime das capacidades e configurações do SQLite."""

    sqlite_version: str
    python_version: str
    dbconfig: dict[str, object]
    limits: dict[str, int]
    extension_loading_enabled: bool
    capabilities: dict[str, bool]
    unavailable: tuple[str, ...] = ()
    database_path: str = ""
    schema_version: int = 0
    app_version: str = "unknown"
    page_size: int = 0
    journal_mode: str = ""
    wal_autocheckpoint: int = 0
    journal_size_limit: int = 0


@runtime_checkable
class UnitOfWorkPort(Protocol):
    """Contrato de unidade de trabalho com transação controlada pela aplicação."""

    def begin_write(self: UnitOfWorkPort) -> None:
        """Inicia uma transação explícita de escrita (``BEGIN IMMEDIATE``)."""
        ...

    def commit(self: UnitOfWorkPort) -> None:
        """Confirma a transação corrente."""
        ...

    def rollback(self: UnitOfWorkPort) -> None:
        """Desfaz a transação corrente."""
        ...

    def __enter__(self: UnitOfWorkPort) -> Self:
        """Abre a unidade de trabalho."""
        ...

    def __exit__(
        self: UnitOfWorkPort,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Fecha a unidade de trabalho, revertendo transação aberta em falha."""
        ...


@runtime_checkable
class BackupPort(Protocol):
    """Contrato de backup, restauração e retenção do banco local."""

    def create_backup(self: BackupPort, *, label: str | None = None) -> BackupInfo:
        """Gera um backup consistente e verificado."""
        ...

    def restore_backup(self: BackupPort, backup_path: Path) -> None:
        """Restaura um backup validado sob exclusividade."""
        ...

    def prune_backups(self: BackupPort) -> int:
        """Aplica a retenção de backups e retorna quantos foram removidos."""
        ...


@runtime_checkable
class IntegrityPort(Protocol):
    """Contrato de verificação de integridade do banco e das relações."""

    def check(self: IntegrityPort) -> IntegrityReport:
        """Verifica integridade estrutural e restrições relacionais."""
        ...


@runtime_checkable
class PersistenceDiagnosticsPort(Protocol):
    """Contrato de diagnóstico em runtime da persistência."""

    def snapshot(self: PersistenceDiagnosticsPort) -> PersistenceDiagnosticsSnapshot:
        """Captura versões, opções, limites, extensões e capacidades."""
        ...


__all__ = [
    "BackupInfo",
    "BackupPort",
    "IntegrityPort",
    "IntegrityReport",
    "PersistenceDiagnosticsPort",
    "PersistenceDiagnosticsSnapshot",
    "UnitOfWorkPort",
]
