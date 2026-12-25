"""Contrato de validação de equivalência e cutover por domínio.

A validação de equivalência precisa ser aprovada antes do cutover; o cutover
exige backup verificável, troca explicitamente a fonte de verdade para SQLite
e mantém caminho de rollback para o backup e os arquivos legados, que nunca
são movidos ou alterados.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from flowscope.application.persistence_ports import BackupPort
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceCutoverError,
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.paths import DataPaths

#: Cache em memória da fonte ativa, compartilhado por banco e domínio.
_ACTIVE_SOURCE_CACHE: dict[tuple[str, str], str] = {}
_ACTIVE_SOURCE_LOCK = threading.Lock()

_DDL_CUTOVER = """
CREATE TABLE IF NOT EXISTS cutover_state (
    domain TEXT PRIMARY KEY,
    legacy_source TEXT NOT NULL,
    active_source TEXT NOT NULL DEFAULT 'legacy',
    equivalence_validated INTEGER NOT NULL DEFAULT 0,
    backup_path TEXT,
    updated_at TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class EquivalenceCheck:
    """Resultado de uma comparação entre legado e banco para um domínio."""

    name: str
    passed: bool
    details: str = ""


@dataclass(frozen=True)
class EquivalenceReport:
    """Relatório consolidado da validação de equivalência."""

    passed: bool
    checks: tuple[EquivalenceCheck, ...]

    @property
    def failures(self: EquivalenceReport) -> tuple[EquivalenceCheck, ...]:
        """Lista das verificações reprovadas."""
        return tuple(check for check in self.checks if not check.passed)


@dataclass(frozen=True)
class CutoverResult:
    """Estado resultante de um cutover concluído."""

    domain: str
    active_source: str
    legacy_source: str
    backup_path: Path


def validate_equivalence(
    checks: Iterable[EquivalenceCheck],
) -> EquivalenceReport:
    """Consolida comparações de equivalência; validação vazia é reprovada."""
    lista = tuple(checks)
    if not lista:
        raise PersistenceValidationError(
            "Validação de equivalência exige ao menos uma comparação"
        )
    return EquivalenceReport(
        passed=all(check.passed for check in lista), checks=lista
    )


class CutoverService:
    """Controla validação, cutover explícito e rollback por domínio."""

    def __init__(
        self: CutoverService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup_service: BackupPort,
    ) -> None:
        """Recebe gerenciador, caminhos lógicos e serviço de backup."""
        self._manager = manager
        self._paths = paths
        self._backup = backup_service
        self._state_table_ready = False

    def validate_domain(
        self: CutoverService, domain: str, checks: Iterable[EquivalenceCheck]
    ) -> EquivalenceReport:
        """Registra o resultado da validação de equivalência do domínio."""
        _validate_domain_name(domain)
        report = validate_equivalence(checks)
        self._ensure_state_table()
        with self._manager.write_transaction() as connection:
            connection.execute(
                "INSERT INTO cutover_state "
                "(domain, legacy_source, active_source, equivalence_validated, "
                "updated_at) VALUES (?, ?, 'legacy', ?, ?) "
                "ON CONFLICT(domain) DO UPDATE SET "
                "equivalence_validated = CASE "
                "WHEN cutover_state.active_source = 'sqlite' "
                "THEN cutover_state.equivalence_validated "
                "ELSE excluded.equivalence_validated END, "
                "updated_at = excluded.updated_at",
                (
                    domain,
                    str(self._paths.legacy_root),
                    1 if report.passed else 0,
                    _now(),
                ),
            )
        return report

    def cutover(self: CutoverService, domain: str, *, legacy_source: str | None = None) -> CutoverResult:
        """Executa cutover explícito após validação e backup obrigatório."""
        _validate_domain_name(domain)
        self._ensure_state_table()
        row = self._state(domain)
        if row is None or not row["equivalence_validated"]:
            raise PersistenceCutoverError(
                f"Cutover bloqueado: validação de equivalência não aprovada "
                f"para {domain}"
            )
        origem_legada = legacy_source or row["legacy_source"]
        try:
            info = self._backup.create_backup(label=f"cutover-{domain}")
        except PersistenceError as exc:
            raise PersistenceCutoverError(
                f"Cutover bloqueado: backup obrigatório falhou: {exc}"
            ) from exc
        with self._manager.write_transaction() as connection:
            connection.execute(
                "UPDATE cutover_state SET legacy_source = ?, active_source = 'sqlite', "
                "backup_path = ?, updated_at = ? WHERE domain = ?",
                (origem_legada, str(info.path), _now(), domain),
            )
        self._registrar_fonte_ativa(domain, "sqlite")
        return CutoverResult(
            domain=domain,
            active_source="sqlite",
            legacy_source=origem_legada,
            backup_path=info.path,
        )

    def rollback(self: CutoverService, domain: str) -> None:
        """Restaura o backup do cutover para recuperação de dados no SQLite.

        O cutover é one-way: a restauração não reativa a leitura/gravação
        legada e mantém ``active_source='sqlite'``.
        """
        self.restaurar_backup(domain)

    def restaurar_backup(
        self: CutoverService,
        domain: str,
        backup_path: Path | None = None,
    ) -> Path:
        """Restaura backup para recuperação de dados mantendo SQLite ativo."""
        _validate_domain_name(domain)
        self._ensure_state_table()
        row = self._state(domain)
        if row is None or row["active_source"] != "sqlite":
            raise PersistenceCutoverError(
                f"Domínio sem cutover ativo para restauração: {domain}"
            )
        caminho = backup_path or (
            Path(str(row["backup_path"])) if row["backup_path"] else None
        )
        if caminho is None:
            raise PersistenceCutoverError(
                f"Domínio sem backup registrado para restauração: {domain}"
            )
        try:
            self._backup.restore_backup(Path(caminho))
        except PersistenceError as exc:
            raise PersistenceCutoverError(
                f"Restauração de {domain} falhou ao restaurar backup: {exc}"
            ) from exc
        with self._manager.write_transaction() as connection:
            connection.execute(
                "UPDATE cutover_state SET active_source = 'sqlite', "
                "equivalence_validated = 1, updated_at = ? WHERE domain = ?",
                (_now(), domain),
            )
        self._registrar_fonte_ativa(domain, "sqlite")
        return Path(caminho)

    def active_source(self: CutoverService, domain: str) -> str:
        """Retorna a fonte de verdade ativa do domínio (``legacy``/``sqlite``)."""
        _validate_domain_name(domain)
        chave = self._cache_key(domain)
        with _ACTIVE_SOURCE_LOCK:
            if chave in _ACTIVE_SOURCE_CACHE:
                return _ACTIVE_SOURCE_CACHE[chave]
        self._ensure_state_table()
        row = self._state(domain)
        valor = str(row["active_source"]) if row is not None else "legacy"
        with _ACTIVE_SOURCE_LOCK:
            _ACTIVE_SOURCE_CACHE[chave] = valor
        return valor

    def _cache_key(self: CutoverService, domain: str) -> tuple[str, str]:
        """Retorna a chave compartilhada de cache para banco e domínio."""
        banco = str(self._manager.db_path.resolve())
        return (banco, domain)

    def _registrar_fonte_ativa(
        self: CutoverService, domain: str, fonte: str
    ) -> None:
        """Atualiza o cache compartilhado da fonte ativa do domínio."""
        chave = self._cache_key(domain)
        with _ACTIVE_SOURCE_LOCK:
            _ACTIVE_SOURCE_CACHE[chave] = fonte

    def legacy_reference(self: CutoverService, path: Path | str) -> str:
        """Retorna referência relativa à raiz lógica para um caminho legado."""
        return self._paths.legacy_relative_path(path)

    def resolve_legacy_reference(self: CutoverService, relative_path: str) -> Path:
        """Resolve referência relativa preservada para o caminho legado atual."""
        return self._paths.resolve_legacy_path(relative_path)

    def _ensure_state_table(self: CutoverService) -> None:
        """Garante a existência da tabela de estado de cutover."""
        if self._state_table_ready:
            return
        try:
            with self._manager.write_transaction() as connection:
                connection.execute(_DDL_CUTOVER)
        except PersistenceError as exc:
            raise PersistenceCutoverError(
                f"Falha ao preparar controle de cutover: {exc}"
            ) from exc
        self._state_table_ready = True

    def _state(self: CutoverService, domain: str) -> dict[str, object] | None:
        """Lê o estado persistido de um domínio."""
        with self._manager.connection() as connection:
            linha = connection.execute(
                "SELECT legacy_source, active_source, equivalence_validated, "
                "backup_path FROM cutover_state WHERE domain = ?",
                (domain,),
            ).fetchone()
        if linha is None:
            return None
        return {
            "legacy_source": str(linha[0]),
            "active_source": str(linha[1]),
            "equivalence_validated": bool(linha[2]),
            "backup_path": str(linha[3]) if linha[3] is not None else None,
        }


def _validate_domain_name(domain: str) -> None:
    """Exige identificador de domínio não vazio."""
    if not isinstance(domain, str) or not domain.strip():
        raise PersistenceValidationError("Domínio de cutover não informado")


def _now() -> str:
    """Retorna o instante UTC em ISO-8601."""
    return datetime.now(UTC).isoformat()


__all__ = [
    "CutoverResult",
    "CutoverService",
    "EquivalenceCheck",
    "EquivalenceReport",
    "validate_equivalence",
]
