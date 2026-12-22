"""Controle de execução das importações legadas (tabela ``import_runs``)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

from flowscope.infrastructure.persistence.schema_meta import TABELA_IMPORT_RUNS


@dataclass(frozen=True)
class ImportRunReport:
    """Relatório de uma execução de importação legada."""

    run_id: int
    domain: str
    dataset: str
    source: str
    data_type: str
    status: str
    records_read: int
    records_inserted: int
    records_updated: int
    records_ignored: int
    records_inconsistent: int
    inconsistencies: tuple[str, ...]
    checkpoint: str | None
    started_at: str
    finished_at: str | None
    error_message: str | None

    @property
    def total_accounted(self: ImportRunReport) -> int:
        """Soma de todos os desfechos contabilizados na execução."""
        return (
            self.records_inserted
            + self.records_updated
            + self.records_ignored
            + self.records_inconsistent
        )

    def as_dict(self: ImportRunReport) -> dict[str, object]:
        """Retorna o relatório como dicionário serializável."""
        return {
            "run_id": self.run_id,
            "domain": self.domain,
            "dataset": self.dataset,
            "source": self.source,
            "data_type": self.data_type,
            "status": self.status,
            "records_read": self.records_read,
            "records_inserted": self.records_inserted,
            "records_updated": self.records_updated,
            "records_ignored": self.records_ignored,
            "records_inconsistent": self.records_inconsistent,
            "inconsistencies": list(self.inconsistencies),
            "checkpoint": self.checkpoint,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error_message": self.error_message,
        }


def create_run(
    connection: sqlite3.Connection,
    *,
    domain: str,
    dataset: str,
    source: str,
    data_type: str,
    period_start: str | None,
    period_end: str | None,
    app_version: str,
) -> int:
    """Insere uma execução com status ``running`` e devolve o ID."""
    cursor = connection.execute(
        f"INSERT INTO {TABELA_IMPORT_RUNS} "
        "(domain, dataset, source, data_type, period_start, period_end, "
        "status, started_at, app_version) "
        "VALUES (?, ?, ?, ?, ?, ?, 'running', ?, ?)",
        (
            domain,
            dataset,
            source,
            data_type,
            period_start,
            period_end,
            datetime.now(UTC).isoformat(),
            app_version,
        ),
    )
    return int(cursor.lastrowid)


def update_run_progress(
    connection: sqlite3.Connection,
    run_id: int,
    *,
    records_read: int,
    records_inserted: int,
    records_updated: int,
    records_ignored: int,
    records_inconsistent: int,
    checkpoint: str | None,
    inconsistencies: list[str],
) -> None:
    """Atualiza contadores, checkpoint e inconsistências da execução."""
    connection.execute(
        f"UPDATE {TABELA_IMPORT_RUNS} SET "
        "records_read = ?, records_inserted = ?, records_updated = ?, "
        "records_ignored = ?, records_inconsistent = ?, checkpoint = ?, "
        "inconsistencies_json = ? WHERE id = ?",
        (
            records_read,
            records_inserted,
            records_updated,
            records_ignored,
            records_inconsistent,
            checkpoint,
            json.dumps(inconsistencies, ensure_ascii=False),
            run_id,
        ),
    )


def finish_run(
    connection: sqlite3.Connection,
    run_id: int,
    *,
    status: str,
    checkpoint: str | None,
    error_message: str | None = None,
) -> None:
    """Finaliza a execução com status, checkpoint e eventual erro."""
    connection.execute(
        f"UPDATE {TABELA_IMPORT_RUNS} SET status = ?, checkpoint = ?, "
        "error_message = ?, finished_at = ? WHERE id = ?",
        (
            status,
            checkpoint,
            error_message,
            datetime.now(UTC).isoformat(),
            run_id,
        ),
    )


def load_report(connection: sqlite3.Connection, run_id: int) -> ImportRunReport:
    """Lê o relatório persistido de uma execução."""
    linha = connection.execute(
        f"SELECT id, domain, dataset, source, data_type, status, "
        "records_read, records_inserted, records_updated, records_ignored, "
        "records_inconsistent, inconsistencies_json, checkpoint, started_at, "
        f"finished_at, error_message FROM {TABELA_IMPORT_RUNS} WHERE id = ?",
        (run_id,),
    ).fetchone()
    if linha is None:
        raise LookupError(f"Execução de importação não encontrada: {run_id}")
    return _row_to_report(linha)


def _row_to_report(linha: tuple[object, ...]) -> ImportRunReport:
    """Retorna o relatório tipado a partir de uma linha de ``import_runs``."""
    inconsistencias = _decode_inconsistencies(linha[11])
    return ImportRunReport(
        run_id=int(linha[0]),
        domain=str(linha[1]),
        dataset=str(linha[2]),
        source=str(linha[3]),
        data_type=str(linha[4]),
        status=str(linha[5]),
        records_read=int(linha[6]),
        records_inserted=int(linha[7]),
        records_updated=int(linha[8]),
        records_ignored=int(linha[9]),
        records_inconsistent=int(linha[10]),
        inconsistencies=inconsistencias,
        checkpoint=str(linha[12]) if linha[12] is not None else None,
        started_at=str(linha[13]),
        finished_at=str(linha[14]) if linha[14] is not None else None,
        error_message=str(linha[15]) if linha[15] is not None else None,
    )


def _decode_inconsistencies(raw: object) -> tuple[str, ...]:
    """Decodifica a lista JSON de inconsistências com tolerância a falhas."""
    if not isinstance(raw, str) or not raw:
        return ()
    try:
        dados = json.loads(raw)
    except json.JSONDecodeError:
        return (raw,)
    if not isinstance(dados, list):
        return (str(dados),)
    return tuple(str(item) for item in dados)


__all__ = [
    "ImportRunReport",
    "create_run",
    "finish_run",
    "load_report",
    "update_run_progress",
]
