"""Repositório SQLite do snapshot corrente e do cache pré-calculado de Performance.

O snapshot é único (``id=1``) e normalizado em benchmarks/tickers; o cache é
indexado pela chave lógica versionada. Leituras toleram ausência, schema
divergente e registro inválido retornando ausência sem recalcular.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime

from flowscope.application.performance.modelos import (
    PerformanceCacheKey,
    benchmark_de_dict,
    benchmark_para_dict,
)
from flowscope.application.performance.snapshot import (
    SCHEMA_VERSION_SNAPSHOT,
    snapshot_de_dict,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.performance_codecs import (
    TABLE_CACHE_TICKER,
    TABLE_SNAPSHOT_TICKER,
    PerformanceCodec,
)

logger = logging.getLogger("flowscope")


def _json(value: object, default: object) -> str:
    """Serializa um valor JSON tolerando falha de codificação."""
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return json.dumps(default)


def _parse_json(value: object, expected: type) -> object | None:
    """Interpreta um campo JSON e valida o tipo esperado."""
    if value is None:
        return expected()
    try:
        parsed = json.loads(str(value))
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, expected) else None


def _hash_resultado(resultado: Mapping[str, object]) -> str:
    """Calcula o hash estável do resultado do benchmark."""
    serializado = json.dumps(
        dict(resultado),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(serializado.encode("utf-8")).hexdigest()


class PerformanceRepository:
    """Implementa snapshot e cache de Performance no SQLite."""

    def __init__(
        self: PerformanceRepository,
        manager: DatabaseManager,
        *,
        codec: PerformanceCodec | None = None,
        now: object | None = None,
    ) -> None:
        """Recebe o gerenciador, o codec e o relógio injetável."""
        self._manager = manager
        self._codec = codec or PerformanceCodec()
        self._now = now or (lambda: datetime.now(UTC))

    @property
    def codec(self: PerformanceRepository) -> PerformanceCodec:
        """Retorna o codec central de Performance."""
        return self._codec

    def ler_snapshot(self: PerformanceRepository) -> dict | None:
        """Lê o snapshot corrente, tratando ausência/divergência como ausência."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT schema_version, source, ref_date, period_days, "
                "sampling_method, cached_at, default_benchmark, "
                "benchmarks_json, ticker_types_json "
                "FROM performance_snapshot WHERE id = 1"
            ).fetchone()
            if linha is None:
                return None
            if int(linha[0]) != SCHEMA_VERSION_SNAPSHOT:
                logger.warning(
                    "Performance: snapshot SQLite com schema divergente (%s != %s); "
                    "tratando como ausente",
                    linha[0],
                    SCHEMA_VERSION_SNAPSHOT,
                )
                return None
            benchmarks = _parse_json(linha[7], list)
            ticker_types = _parse_json(linha[8], dict)
            if benchmarks is None or ticker_types is None:
                logger.warning(
                    "Performance: snapshot SQLite com metadados inválidos; "
                    "tratando como ausente"
                )
                return None
            try:
                snapshot = self._montar_snapshot(
                    conn, linha, benchmarks, ticker_types
                )
            except (
                PersistenceError,
                PersistenceDecimalError,
                ValueError,
                TypeError,
            ):
                logger.warning(
                    "Performance: snapshot SQLite inválido; tratando como ausente",
                    exc_info=True,
                )
                return None
        if snapshot_de_dict(snapshot) is None:
            logger.warning(
                "Performance: snapshot SQLite inválido; tratando como ausente"
            )
            return None
        return snapshot

    def _montar_snapshot(
        self: PerformanceRepository,
        conn: object,
        linha: tuple[object, ...],
        benchmarks: list,
        ticker_types: dict,
    ) -> dict:
        """Reconstrói o snapshot a partir das linhas normalizadas."""
        resultados = self._ler_resultados(conn, TABLE_SNAPSHOT_TICKER)
        return {
            "schema_version": int(linha[0]),
            "source": str(linha[1]),
            "ref_date": str(linha[2]),
            "period_days": int(linha[3]),
            "sampling_method": str(linha[4]),
            "cached_at": str(linha[5]),
            "default": linha[6],
            "benchmarks": list(benchmarks),
            "ticker_types": dict(ticker_types),
            "results": resultados,
        }

    def _ler_resultados(
        self: PerformanceRepository, conn: object, table: str
    ) -> dict[str, dict[str, object]]:
        """Lê benchmarks e tickers normalizados do snapshot."""
        resultados: dict[str, dict[str, object]] = {}
        benchmarks = conn.execute(  # type: ignore[attr-defined]
            "SELECT benchmark, index_available, return_basis "
            "FROM performance_snapshot_benchmark ORDER BY ordem, benchmark"
        ).fetchall()
        for bench, index_available, return_basis in benchmarks:
            resultados[str(bench)] = {
                "benchmark": str(bench),
                "index_available": bool(index_available),
                "return_basis": str(return_basis),
                "tickers": [],
            }
        tickers = conn.execute(  # type: ignore[attr-defined]
            "SELECT benchmark, ticker, ticker_return, index_return, "
            "excess_pp, observations, suspicious_event "
            "FROM performance_snapshot_ticker ORDER BY benchmark, ordem, ticker"
        ).fetchall()
        for (
            benchmark,
            ticker,
            ticker_return,
            index_return,
            excess_pp,
            observations,
            suspicious_event,
        ) in tickers:
            item = self._codec.decode_ticker(
                table,
                str(ticker),
                ticker_return,
                index_return,
                excess_pp,
                observations,
                suspicious_event,
            )
            destino = resultados.setdefault(
                str(benchmark),
                {
                    "benchmark": str(benchmark),
                    "index_available": True,
                    "return_basis": "price",
                    "tickers": [],
                },
            )
            destino["tickers"].append(item)  # type: ignore[union-attr]
        return resultados

    def gravar_snapshot(self: PerformanceRepository, snapshot: dict) -> bool:
        """Grava o snapshot de forma atômica na transação do banco."""
        if not isinstance(snapshot, dict) or snapshot_de_dict(snapshot) is None:
            logger.warning(
                "Performance: snapshot inválido; não será gravado no SQLite"
            )
            return False
        try:
            self._gravar_snapshot(snapshot)
        except (PersistenceError, PersistenceValidationError) as exc:
            logger.warning(
                "Performance: falha ao gravar snapshot no SQLite: %s", exc
            )
            return False
        return True

    def _gravar_snapshot(
        self: PerformanceRepository, snapshot: Mapping[str, object]
    ) -> None:
        """Substitui o snapshot corrente em uma transação própria."""
        with self._manager.write_transaction() as conn:
            self.gravar_snapshot_em(conn, snapshot)

    def gravar_snapshot_em(
        self: PerformanceRepository,
        conn: object,
        snapshot: Mapping[str, object],
    ) -> None:
        """Substitui o snapshot e suas projeções na transação recebida."""
        resultados = snapshot.get("results")
        if not isinstance(resultados, dict):
            raise PersistenceValidationError("Snapshot sem resultados")
        agora = self._now().isoformat()  # type: ignore[attr-defined]
        conn.execute("DELETE FROM performance_snapshot WHERE id = 1")  # type: ignore[attr-defined]
        conn.execute(  # type: ignore[attr-defined]
            "INSERT INTO performance_snapshot "
            "(id, schema_version, source, ref_date, period_days, "
            "sampling_method, cached_at, default_benchmark, "
            "benchmarks_json, ticker_types_json, atualizado_em) "
            "VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                int(snapshot["schema_version"]),  # type: ignore[arg-type]
                str(snapshot["source"]),
                str(snapshot["ref_date"]),
                int(snapshot["period_days"]),  # type: ignore[arg-type]
                str(snapshot["sampling_method"]),
                str(snapshot["cached_at"]),
                snapshot.get("default"),
                _json(snapshot.get("benchmarks", []), []),
                _json(snapshot.get("ticker_types", {}), {}),
                agora,
            ),
        )
        for ordem, (benchmark, resultado) in enumerate(resultados.items()):
            self._gravar_benchmark(conn, benchmark, resultado, ordem)

    def _gravar_benchmark(
        self: PerformanceRepository,
        conn: object,
        benchmark: str,
        resultado: object,
        ordem: int,
    ) -> None:
        """Grava um benchmark e seus tickers normalizados."""
        if not isinstance(resultado, dict):
            raise PersistenceValidationError(
                f"Benchmark {benchmark} inválido no snapshot"
            )
        benchmark_nome = str(resultado.get("benchmark", benchmark))
        conn.execute(  # type: ignore[attr-defined]
            "INSERT INTO performance_snapshot_benchmark "
            "(snapshot_id, benchmark, index_available, return_basis, ordem) "
            "VALUES (1, ?, ?, ?, ?)",
            (
                benchmark_nome,
                1 if resultado.get("index_available", True) else 0,
                str(resultado.get("return_basis", "price")),
                ordem,
            ),
        )
        itens = resultado.get("tickers", [])
        if not isinstance(itens, list):
            raise PersistenceValidationError(
                f"Tickers inválidos no benchmark {benchmark}"
            )
        for posicao, item in enumerate(itens):
            convertido = self._codec.encode_ticker(
                TABLE_SNAPSHOT_TICKER, item  # type: ignore[arg-type]
            )
            conn.execute(  # type: ignore[attr-defined]
                "INSERT INTO performance_snapshot_ticker "
                "(snapshot_id, benchmark, ticker, ticker_return, index_return, "
                "excess_pp, observations, suspicious_event, ordem) "
                "VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    benchmark_nome,
                    convertido["ticker"],
                    convertido["ticker_return"],
                    convertido["index_return"],
                    convertido["excess_pp"],
                    convertido["observations"],
                    convertido["suspicious_event"],
                    posicao,
                ),
            )

    def obter_cache(
        self: PerformanceRepository, chave: PerformanceCacheKey
    ) -> dict | None:
        """Lê o resultado do cache pela chave lógica, ou ``None`` em ausência."""
        identidade = chave.identidade()
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT chave, schema_version, indice, return_basis "
                "FROM performance_cache WHERE chave = ?",
                (identidade,),
            ).fetchone()
            if linha is None:
                return None
            if int(linha[1]) != chave.schema_version:
                return None
            try:
                resultado = self._montar_resultado_cache(conn, chave, linha)
            except (
                PersistenceError,
                PersistenceDecimalError,
                ValueError,
                TypeError,
            ):
                logger.warning(
                    "Performance: cache SQLite inválido para %s; "
                    "tratando como ausência",
                    chave.index,
                    exc_info=True,
                )
                return None
        if benchmark_de_dict(resultado) is None:
            logger.warning(
                "Performance: cache SQLite inválido para %s; "
                "tratando como ausência",
                chave.index,
            )
            return None
        return resultado

    def _montar_resultado_cache(
        self: PerformanceRepository,
        conn: object,
        chave: PerformanceCacheKey,
        linha: tuple[object, ...],
    ) -> dict:
        """Reconstrói o resultado do cache a partir das linhas."""
        benchmark = str(linha[2])
        linhas = conn.execute(  # type: ignore[attr-defined]
            "SELECT benchmark, ticker, ticker_return, index_return, "
            "excess_pp, observations, suspicious_event "
            "FROM performance_cache_ticker WHERE chave = ? "
            "ORDER BY ordem, ticker",
            (str(linha[0]),),
        ).fetchall()
        tickers = [
            self._codec.decode_ticker(
                TABLE_CACHE_TICKER,
                str(ticker),
                ticker_return,
                index_return,
                excess_pp,
                observations,
                suspicious_event,
            )
            for (
                _bench,
                ticker,
                ticker_return,
                index_return,
                excess_pp,
                observations,
                suspicious_event,
            ) in linhas
        ]
        return {
            "benchmark": benchmark,
            "index_available": True,
            "return_basis": str(linha[3]),
            "tickers": tickers,
        }

    def registrar_cache(
        self: PerformanceRepository,
        chave: PerformanceCacheKey,
        resultado: dict,
    ) -> None:
        """Grava o resultado do benchmark pela chave lógica, sem dual-write."""
        validado = benchmark_de_dict(resultado)
        if validado is None:
            logger.warning(
                "Performance: resultado inválido para cache de %s",
                chave.index,
            )
            return
        try:
            self._registrar_cache(chave, benchmark_para_dict(validado))
        except (
            PersistenceError,
            PersistenceValidationError,
            PersistenceDecimalError,
        ) as exc:
            logger.warning(
                "Performance: falha ao gravar cache de %s no SQLite: %s",
                chave.index,
                exc,
            )

    def _registrar_cache(
        self: PerformanceRepository,
        chave: PerformanceCacheKey,
        resultado: dict,
    ) -> None:
        """Substitui o registro da chave lógica em transação própria."""
        with self._manager.write_transaction() as conn:
            self.registrar_cache_em(conn, chave, resultado)

    def registrar_cache_em(
        self: PerformanceRepository,
        conn: object,
        chave: PerformanceCacheKey,
        resultado: dict,
    ) -> None:
        """Substitui o registro da chave lógica na transação recebida."""
        agora = self._now().isoformat()  # type: ignore[attr-defined]
        identidade = chave.identidade()
        itens = resultado.get("tickers", [])
        if not isinstance(itens, list):
            raise PersistenceValidationError("Tickers inválidos no cache")
        convertidos = [
            self._codec.encode_ticker(TABLE_CACHE_TICKER, item)
            for item in itens
        ]
        conn.execute(  # type: ignore[attr-defined]
            "DELETE FROM performance_cache WHERE chave = ?",
            (identidade,),
        )
        conn.execute(  # type: ignore[attr-defined]
            "INSERT INTO performance_cache "
            "(chave, schema_version, indice, ref_date, period_days, "
            "sampling_method, tickers_key, return_basis, hash_conteudo, "
            "cached_at, atualizado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                identidade,
                chave.schema_version,
                chave.index,
                chave.ref_date.isoformat(),
                chave.period_days,
                chave.sampling_method,
                ",".join(chave.tickers),
                chave.return_basis,
                _hash_resultado(resultado),
                agora,
                agora,
            ),
        )
        for posicao, item in enumerate(convertidos):
            conn.execute(  # type: ignore[attr-defined]
                "INSERT INTO performance_cache_ticker "
                "(chave, benchmark, ticker, ticker_return, index_return, "
                "excess_pp, observations, suspicious_event, ordem) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    identidade,
                    str(resultado.get("benchmark", chave.index)),
                    item["ticker"],
                    item["ticker_return"],
                    item["index_return"],
                    item["excess_pp"],
                    item["observations"],
                    item["suspicious_event"],
                    posicao,
                ),
            )

    def listar_cache(
        self: PerformanceRepository,
    ) -> dict[str, dict[str, object]]:
        """Lista todos os resultados de cache persistidos por chave."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT chave, schema_version, indice, ref_date, period_days, "
                "sampling_method, tickers_key, return_basis "
                "FROM performance_cache"
            ).fetchall()
            resultados: dict[str, dict[str, object]] = {}
            for linha in linhas:
                chave = _chave_de_linha(linha)
                try:
                    resultado = self._montar_resultado_cache(
                        conn, chave, (linha[0], linha[1], linha[2], linha[7])
                    )
                except (
                    PersistenceError,
                    PersistenceDecimalError,
                    ValueError,
                    TypeError,
                ):
                    continue
                resultados[str(linha[0])] = resultado
        return resultados


def _chave_de_linha(linha: tuple[object, ...]) -> PerformanceCacheKey:
    """Reconstrói a chave lógica a partir de uma linha do cache."""
    from datetime import date as _date

    tickers_raw = str(linha[6])
    return PerformanceCacheKey(
        schema_version=int(linha[1]),
        index=str(linha[2]),
        ref_date=_date.fromisoformat(str(linha[3])),
        period_days=int(linha[4]),
        sampling_method=str(linha[5]),
        tickers=tuple(t for t in tickers_raw.split(",") if t),
        return_basis=str(linha[7]),
    )


__all__ = ["PerformanceCodec", "PerformanceRepository", "_chave_de_linha"]
