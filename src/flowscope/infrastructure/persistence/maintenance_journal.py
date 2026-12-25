"""Journal persistente das operações de manutenção da persistência."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import parse_dt

#: Operações de manutenção rastreadas no journal.
KINDS_MANUTENCAO = (
    "optimize",
    "checkpoint",
    "integrity",
    "vacuum",
    "retention",
)


class JournalManutencao:
    """Registra e consulta execuções de manutenção em transações curtas."""

    def __init__(self: JournalManutencao, manager: DatabaseManager) -> None:
        """Recebe o gerenciador central de conexões."""
        self._manager = manager

    def iniciar(
        self: JournalManutencao, kind: str, started_at: datetime | str
    ) -> int:
        """Cria uma execução ``running`` e invalida execuções presas do tipo."""
        instante = _iso(started_at)
        with self._manager.write_transaction() as conn:
            conn.execute(
                "UPDATE maintenance_runs SET status = 'failed', "
                "finished_at = ? WHERE kind = ? AND status = 'running'",
                (instante, kind),
            )
            cursor = conn.execute(
                "INSERT INTO maintenance_runs "
                "(kind, started_at, status, details_json) "
                "VALUES (?, ?, 'running', '{}')",
                (kind, instante),
            )
            return int(cursor.lastrowid)

    def finalizar(
        self: JournalManutencao,
        run_id: int,
        *,
        status: str,
        finished_at: datetime | str,
        details: dict[str, object] | None = None,
    ) -> None:
        """Atualiza a execução com status final e detalhes serializáveis."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "UPDATE maintenance_runs SET status = ?, finished_at = ?, "
                "details_json = ? WHERE id = ?",
                (
                    status,
                    _iso(finished_at),
                    json.dumps(details or {}, ensure_ascii=False, default=str),
                    run_id,
                ),
            )

    def registrar(
        self: JournalManutencao,
        kind: str,
        *,
        status: str,
        started_at: datetime | str,
        finished_at: datetime | str,
        details: dict[str, object] | None = None,
    ) -> int:
        """Registra uma execução completa em uma única transação."""
        with self._manager.write_transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO maintenance_runs "
                "(kind, started_at, finished_at, status, details_json) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    kind,
                    _iso(started_at),
                    _iso(finished_at),
                    status,
                    json.dumps(details or {}, ensure_ascii=False, default=str),
                ),
            )
            return int(cursor.lastrowid)

    def ultima_execucao(
        self: JournalManutencao, kind: str, *, status: str | None = None
    ) -> datetime | None:
        """Retorna o instante de início da última execução do tipo."""
        sql = (
            "SELECT started_at FROM maintenance_runs WHERE kind = ? "
            "ORDER BY id DESC LIMIT 1"
        )
        parametros: tuple[object, ...] = (kind,)
        if status is not None:
            sql = (
                "SELECT started_at FROM maintenance_runs "
                "WHERE kind = ? AND status = ? ORDER BY id DESC LIMIT 1"
            )
            parametros = (kind, status)
        with self._manager.connection() as conn:
            linha = conn.execute(sql, parametros).fetchone()
        return parse_dt(linha[0]) if linha is not None else None

    def ultimo_resultado(
        self: JournalManutencao, kind: str
    ) -> dict[str, object] | None:
        """Retorna a última execução completa do tipo, ou ``None``."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT id, kind, started_at, finished_at, status, "
                "details_json FROM maintenance_runs WHERE kind = ? "
                "ORDER BY id DESC LIMIT 1",
                (kind,),
            ).fetchone()
        return _linha_para_dict(linha) if linha is not None else None

    def ultimos_resultados(
        self: JournalManutencao,
    ) -> dict[str, dict[str, object]]:
        """Retorna o último resultado conhecido de cada tipo de manutenção."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT id, kind, started_at, finished_at, status, "
                "details_json FROM maintenance_runs ORDER BY id DESC"
            ).fetchall()
        resultados: dict[str, dict[str, object]] = {}
        for linha in linhas:
            kind = str(linha[1])
            if kind not in resultados:
                resultados[kind] = _linha_para_dict(linha)
        return resultados


def _iso(valor: datetime | str) -> str:
    """Retorna datetime em ISO-8601 UTC ou o texto original."""
    if isinstance(valor, datetime):
        if valor.tzinfo is None:
            valor = valor.replace(tzinfo=UTC)
        return valor.astimezone(UTC).isoformat()
    return str(valor)


def _linha_para_dict(linha: tuple[Any, ...]) -> dict[str, object]:
    """Serializa uma linha de ``maintenance_runs``."""
    return {
        "id": int(linha[0]),
        "kind": str(linha[1]),
        "started_at": str(linha[2]),
        "finished_at": str(linha[3]) if linha[3] is not None else None,
        "status": str(linha[4]),
        "details": _parse_details(linha[5]),
    }


def _parse_details(valor: object) -> dict[str, object]:
    """Decodifica detalhes JSON tolerando conteúdo inválido."""
    if not isinstance(valor, str) or not valor:
        return {}
    try:
        dados = json.loads(valor)
    except json.JSONDecodeError:
        return {"bruto": valor}
    return dados if isinstance(dados, dict) else {"valor": dados}


__all__ = ["KINDS_MANUTENCAO", "JournalManutencao"]
