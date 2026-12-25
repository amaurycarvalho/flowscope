"""Journal persistente e idempotente do housekeeping."""

from __future__ import annotations

import json
from datetime import datetime

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import parse_dt


class JournalHousekeeping:
    """Registra execuções e itens do housekeeping em transações curtas."""

    def __init__(
        self: JournalHousekeeping, manager: DatabaseManager
    ) -> None:
        """Recebe o gerenciador central."""
        self._manager = manager

    def iniciar_run(
        self: JournalHousekeeping,
        agora: datetime,
        dry_run: bool,
        ttl_dias: int,
    ) -> int:
        """Cria a execução no journal e retorna seu id."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "UPDATE housekeeping_runs SET status = 'failed', "
                "finished_at = ? WHERE status = 'running'",
                (agora.isoformat(),),
            )
            cursor = conn.execute(
                "INSERT INTO housekeeping_runs "
                "(started_at, status, dry_run, ttl_days, detalhes_json) "
                "VALUES (?, 'running', ?, ?, '[]')",
                (agora.isoformat(), 1 if dry_run else 0, ttl_dias),
            )
            return int(cursor.lastrowid)

    def finalizar_run(
        self: JournalHousekeeping,
        run_id: int,
        *,
        status: str,
        finalizado: datetime,
        total_candidatos: int,
        removidos: int,
        preservados: int,
        falhas: int,
        itens: list[dict[str, object]],
    ) -> None:
        """Atualiza a execução com contadores e detalhes."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "UPDATE housekeeping_runs SET finished_at = ?, status = ?, "
                "total_candidatos = ?, removidos = ?, preservados = ?, "
                "falhas = ?, detalhes_json = ? WHERE id = ?",
                (
                    finalizado.isoformat(),
                    status,
                    total_candidatos,
                    removidos,
                    preservados,
                    falhas,
                    json.dumps(
                        {"itens": itens}, ensure_ascii=False, default=str
                    ),
                    run_id,
                ),
            )

    def registrar_item(
        self: JournalHousekeeping,
        run_id: int,
        dominio: str,
        item: dict[str, object],
        agora: datetime,
    ) -> None:
        """Grava um item do journal."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO housekeeping_items "
                "(run_id, dominio, caminho_relativo, acao, motivo, "
                "hash_arquivo, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    dominio,
                    item["caminho_relativo"],
                    item["acao"],
                    item["motivo"],
                    item.get("hash_arquivo"),
                    agora.isoformat(),
                ),
            )

    def registrar_itens(
        self: JournalHousekeeping,
        run_id: int,
        itens: list[tuple[str, dict[str, object]]],
        agora: datetime,
    ) -> None:
        """Grava um lote de itens do journal em uma única transação."""
        if not itens:
            return
        with self._manager.write_transaction() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO housekeeping_items "
                "(run_id, dominio, caminho_relativo, acao, motivo, "
                "hash_arquivo, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        run_id,
                        dominio,
                        item["caminho_relativo"],
                        item["acao"],
                        item["motivo"],
                        item.get("hash_arquivo"),
                        agora.isoformat(),
                    )
                    for dominio, item in itens
                ],
            )

    def registrar_backfill(
        self: JournalHousekeeping,
        run_id: int,
        dominio: str,
        relativo: str,
        agora: datetime,
    ) -> None:
        """Registra o backfill no journal (idempotente por caminho)."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO housekeeping_items "
                "(run_id, dominio, caminho_relativo, acao, motivo, "
                "criado_em) VALUES (?, ?, ?, 'backfill', ?, ?)",
                (
                    run_id,
                    dominio,
                    relativo,
                    "importado_pelo_framework",
                    agora.isoformat(),
                ),
            )

    def ultima_execucao(self: JournalHousekeeping) -> datetime | None:
        """Retorna o instante da última execução não dry-run."""
        with self._manager.connection() as conn:
            row = conn.execute(
                "SELECT started_at FROM housekeeping_runs "
                "WHERE dry_run = 0 AND status = 'completed' "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return parse_dt(row[0]) if row is not None else None

    def existe_dominio_sqlite(self: JournalHousekeeping) -> bool:
        """Indica se algum domínio já está ativo em SQLite."""
        with self._manager.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM cutover_state "
                "WHERE active_source = 'sqlite' LIMIT 1"
            ).fetchone()
        return row is not None


__all__ = ["JournalHousekeeping"]
