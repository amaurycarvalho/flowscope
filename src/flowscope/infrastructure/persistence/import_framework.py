"""Framework de importação legada idempotente, em lotes e retomável.

O framework não conhece domínios: recebe uma fonte que produz lotes com
chaves naturais/hashes e um escritor específico de domínio. Cada lote é
confirmado atomicamente junto com o progresso da execução; falhas revertem o
lote e registram o erro, permitindo retomar do último checkpoint consistente.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from flowscope.infrastructure.persistence import import_control
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceImportError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.schema_meta import TABELA_IMPORT_RUNS

_ESTADOS_ESCRITA = frozenset({"inserted", "updated", "ignored"})
_ESTADOS_RETOMAVEIS = ("failed", "running")


@dataclass(frozen=True)
class ImportRecord:
    """Registro de origem legada com chave natural e hash de conteúdo."""

    natural_key: str
    payload: Mapping[str, object]
    content_hash: str | None = None
    errors: tuple[str, ...] = ()

    @property
    def is_valid(self: ImportRecord) -> bool:
        """Indica se o registro não traz inconsistências de origem."""
        return bool(self.natural_key) and not self.errors

    def resolved_hash(self: ImportRecord) -> str:
        """Retorna o hash informado ou calculado deterministicamente do payload."""
        if self.content_hash:
            return self.content_hash
        return compute_content_hash(self.payload)


@dataclass(frozen=True)
class ImportBatch:
    """Lote de registros e checkpoint consistente após confirmação."""

    records: Sequence[ImportRecord]
    checkpoint: str | None


class ImportSource(Protocol):
    """Fonte de lotes legada, somente leitura, com retomada por checkpoint."""

    def batches(
        self: ImportSource, *, checkpoint: str | None, batch_size: int
    ) -> Iterator[ImportBatch]:
        """Itera lotes a partir do checkpoint informado."""
        ...


class ImportWriter(Protocol):
    """Escritor orientado ao domínio, usando chave natural/hash do framework."""

    def upsert(
        self: ImportWriter, connection: sqlite3.Connection, record: ImportRecord
    ) -> str:
        """Aplica o registro e retorna inserted/updated/ignored."""
        ...


def compute_content_hash(payload: Mapping[str, object]) -> str:
    """Calcula hash SHA-256 estável do payload canônico."""
    serializado = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(serializado.encode("utf-8")).hexdigest()


class ImportFramework:
    """Orquestra importações legadas com lotes transacionais e retomada."""

    def __init__(self: ImportFramework, manager: DatabaseManager, *, app_version: str = "unknown") -> None:
        """Recebe o gerenciador central e a versão da aplicação."""
        self._manager = manager
        self._app_version = app_version

    def execute(
        self: ImportFramework,
        *,
        domain: str,
        dataset: str,
        source_name: str,
        data_type: str,
        source: ImportSource,
        writer: ImportWriter,
        batch_size: int = 100,
        period_start: str | None = None,
        period_end: str | None = None,
        resume: bool = True,
        resume_checkpoint: str | None = None,
    ) -> import_control.ImportRunReport:
        """Executa a importação e devolve o relatório persistido."""
        _validate_execute_args(
            domain, dataset, source_name, data_type, batch_size
        )
        checkpoint_inicial = resume_checkpoint
        if checkpoint_inicial is None and resume:
            checkpoint_inicial = self._find_resume_checkpoint(
                domain, dataset, source_name
            )
        run_id = self._start_run(
            domain=domain,
            dataset=dataset,
            source_name=source_name,
            data_type=data_type,
            period_start=period_start,
            period_end=period_end,
        )
        estado = _RunState(checkpoint=checkpoint_inicial)
        try:
            for batch in source.batches(
                checkpoint=checkpoint_inicial, batch_size=batch_size
            ):
                checkpoint_apos = (
                    batch.checkpoint
                    if batch.checkpoint is not None
                    else estado.checkpoint
                )
                self._apply_batch(
                    run_id,
                    domain,
                    dataset,
                    batch,
                    writer,
                    estado,
                    checkpoint_apos,
                )
                estado.checkpoint = checkpoint_apos
            self._complete_run(run_id, estado)
        except Exception as exc:
            self._fail_run(run_id, estado, exc)
            if isinstance(exc, PersistenceImportError):
                raise
            raise PersistenceImportError(
                f"Importação de {domain}/{dataset} falhou: {exc}"
            ) from exc
        return self._read_report(run_id)

    def _apply_batch(
        self: ImportFramework,
        run_id: int,
        domain: str,
        dataset: str,
        batch: ImportBatch,
        writer: ImportWriter,
        estado: _RunState,
        checkpoint_apos: str | None,
    ) -> None:
        """Processa um lote em transação única com progresso atômico."""
        try:
            with self._manager.write_transaction() as connection:
                for record in batch.records:
                    self._process_record(
                        connection, domain, dataset, run_id, record, writer, estado
                    )
                import_control.update_run_progress(
                    connection,
                    run_id,
                    records_read=estado.read,
                    records_inserted=estado.inserted,
                    records_updated=estado.updated,
                    records_ignored=estado.ignored,
                    records_inconsistent=estado.inconsistent,
                    checkpoint=checkpoint_apos,
                    inconsistencies=estado.inconsistencies,
                )
        except PersistenceImportError:
            raise
        except PersistenceError as exc:
            raise PersistenceImportError(str(exc)) from exc

    def _process_record(
        self: ImportFramework,
        connection: sqlite3.Connection,
        domain: str,
        dataset: str,
        run_id: int,
        record: ImportRecord,
        writer: ImportWriter,
        estado: _RunState,
    ) -> None:
        """Aplica um registro com deduplicação idempotente por chave/hash."""
        estado.read += 1
        if not record.is_valid:
            self._record_inconsistency(estado, record)
            return
        digest = record.resolved_hash()
        existente = self._existing_hash(
            connection, domain, dataset, record.natural_key
        )
        if existente == digest:
            estado.ignored += 1
            return
        if existente is not None:
            self._record_update(connection, domain, dataset, run_id, record, writer, estado, digest)
            return
        self._record_insert(connection, domain, dataset, run_id, record, writer, estado, digest)

    def _record_insert(
        self: ImportFramework,
        connection: sqlite3.Connection,
        domain: str,
        dataset: str,
        run_id: int,
        record: ImportRecord,
        writer: ImportWriter,
        estado: _RunState,
        digest: str,
    ) -> None:
        """Invoca o escritor para registro novo e atualiza o ledger."""
        resultado = writer.upsert(connection, record)
        _validate_writer_result(resultado)
        _count_outcome(estado, resultado)
        if resultado == "inserted":
            self._save_ledger(connection, domain, dataset, run_id, record.natural_key, digest)

    def _record_update(
        self: ImportFramework,
        connection: sqlite3.Connection,
        domain: str,
        dataset: str,
        run_id: int,
        record: ImportRecord,
        writer: ImportWriter,
        estado: _RunState,
        digest: str,
    ) -> None:
        """Trata chave existente com hash divergente via escritor do domínio."""
        resultado = writer.upsert(connection, record)
        _validate_writer_result(resultado)
        _count_outcome(estado, resultado)
        if resultado in ("inserted", "updated"):
            self._save_ledger(connection, domain, dataset, run_id, record.natural_key, digest)

    @staticmethod
    def _record_inconsistency(
        estado: _RunState, record: ImportRecord
    ) -> None:
        """Registra um registro inválido como inconsistência sem interromper."""
        estado.inconsistent += 1
        detalhes = "; ".join(record.errors) if record.errors else "chave natural vazia"
        chave = record.natural_key or "<sem-chave>"
        estado.inconsistencies.append(f"{chave}: {detalhes}")

    def _existing_hash(
        self: ImportFramework,
        connection: sqlite3.Connection,
        domain: str,
        dataset: str,
        natural_key: str,
    ) -> str | None:
        """Consulta o hash previamente confirmado para uma chave natural."""
        linha = connection.execute(
            "SELECT content_hash FROM import_items "
            "WHERE domain = ? AND dataset = ? AND natural_key = ?",
            (domain, dataset, natural_key),
        ).fetchone()
        return str(linha[0]) if linha is not None else None

    def _save_ledger(
        self: ImportFramework,
        connection: sqlite3.Connection,
        domain: str,
        dataset: str,
        run_id: int,
        natural_key: str,
        digest: str,
    ) -> None:
        """Grava/atualiza o ledger de chaves naturais e hashes confirmados."""
        connection.execute(
            "INSERT INTO import_items "
            "(domain, dataset, natural_key, content_hash, run_id, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(domain, dataset, natural_key) DO UPDATE SET "
            "content_hash = excluded.content_hash, run_id = excluded.run_id, "
            "updated_at = excluded.updated_at",
            (
                domain,
                dataset,
                natural_key,
                digest,
                run_id,
                datetime.now(UTC).isoformat(),
            ),
        )

    def _find_resume_checkpoint(
        self: ImportFramework, domain: str, dataset: str, source_name: str
    ) -> str | None:
        """Busca checkpoint de execução falha/interrompida da mesma fonte."""
        with self._manager.connection() as connection:
            linha = connection.execute(
                f"SELECT checkpoint FROM {TABELA_IMPORT_RUNS} "
                "WHERE domain = ? AND dataset = ? AND source = ? "
                "AND status IN (?, ?) AND checkpoint IS NOT NULL "
                "ORDER BY id DESC LIMIT 1",
                (domain, dataset, source_name, *_ESTADOS_RETOMAVEIS),
            ).fetchone()
        return str(linha[0]) if linha is not None and linha[0] else None

    def _start_run(
        self: ImportFramework,
        *,
        domain: str,
        dataset: str,
        source_name: str,
        data_type: str,
        period_start: str | None,
        period_end: str | None,
    ) -> int:
        """Cria o registro de execução com status ``running``."""
        with self._manager.write_transaction() as connection:
            return import_control.create_run(
                connection,
                domain=domain,
                dataset=dataset,
                source=source_name,
                data_type=data_type,
                period_start=period_start,
                period_end=period_end,
                app_version=self._app_version,
            )

    def _complete_run(self: ImportFramework, run_id: int, estado: _RunState) -> None:
        """Marca a execução como concluída com checkpoint final."""
        with self._manager.write_transaction() as connection:
            import_control.finish_run(
                connection,
                run_id,
                status="completed",
                checkpoint=estado.checkpoint,
            )

    def _fail_run(
        self: ImportFramework, run_id: int, estado: _RunState, exc: BaseException
    ) -> None:
        """Registra falha da execução sem perder o último checkpoint confirmado."""
        try:
            with self._manager.write_transaction() as connection:
                import_control.finish_run(
                    connection,
                    run_id,
                    status="failed",
                    checkpoint=estado.checkpoint,
                    error_message=str(exc),
                )
        except PersistenceError:
            pass

    def _read_report(self: ImportFramework, run_id: int) -> import_control.ImportRunReport:
        """Lê o relatório final persistido da execução."""
        with self._manager.connection() as connection:
            return import_control.load_report(connection, run_id)


@dataclass
class _RunState:
    """Estado acumulado dos contadores e inconsistências de uma execução."""

    checkpoint: str | None
    read: int = 0
    inserted: int = 0
    updated: int = 0
    ignored: int = 0
    inconsistent: int = 0
    inconsistencies: list[str] = field(default_factory=list)


def _validate_execute_args(
    domain: str,
    dataset: str,
    source_name: str,
    data_type: str,
    batch_size: int,
) -> None:
    """Valida os identificadores e o tamanho do lote da importação."""
    for nome, valor in (
        ("domain", domain),
        ("dataset", dataset),
        ("source_name", source_name),
        ("data_type", data_type),
    ):
        if not isinstance(valor, str) or not valor.strip():
            raise PersistenceValidationError(f"Importação sem {nome}")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise PersistenceValidationError(
            f"Tamanho de lote inválido: {batch_size!r}"
        )


def _validate_writer_result(resultado: str) -> None:
    """Garante que o escritor retornou um desfecho conhecido."""
    if resultado not in _ESTADOS_ESCRITA:
        raise PersistenceImportError(
            f"Escritor retornou desfecho inválido: {resultado!r}"
        )


def _count_outcome(estado: _RunState, resultado: str) -> None:
    """Incrementa o contador correspondente ao desfecho do escritor."""
    if resultado == "inserted":
        estado.inserted += 1
    elif resultado == "updated":
        estado.updated += 1
    else:
        estado.ignored += 1


__all__ = [
    "ImportBatch",
    "ImportFramework",
    "ImportRecord",
    "ImportSource",
    "ImportWriter",
    "compute_content_hash",
]
