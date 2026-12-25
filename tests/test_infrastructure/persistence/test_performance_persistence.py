from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from flowscope.application.performance.modelos import (
    PerformanceBenchmark,
    PerformanceCacheKey,
    PerformanceTicker,
    benchmark_para_dict,
)
from flowscope.application.performance.snapshot import montar_snapshot
from flowscope.domain.persistence import DOMINIO_PERFORMANCE
from flowscope.infrastructure.performance import JsonPerformanceCache
from flowscope.infrastructure.performance.snapshot_store import (
    JsonPerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.errors import PersistenceDecimalError
from flowscope.infrastructure.persistence.performance_codecs import (
    PerformanceCodec,
)
from flowscope.infrastructure.persistence.performance_gate import (
    GatedPerformanceCache,
    GatedPerformanceSnapshotStore,
    SQLitePerformanceCache,
    SQLitePerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)


def _snapshot() -> dict:
    benchmark = PerformanceBenchmark(
        benchmark="IFIX",
        tickers=(
            PerformanceTicker("XPML11", 1.25, 0.75, 0.5, 0, False),
            PerformanceTicker("HGLG11", -0.5, 0.75, -1.25, 12, True),
        ),
        index_available=True,
        return_basis="total",
    )
    payload = {
        "benchmarks": ["IFIX"],
        "default": "IFIX",
        "ticker_types": {"XPML11": "FII", "HGLG11": "FII"},
        "results": {"IFIX": benchmark_para_dict(benchmark)},
    }
    return montar_snapshot(
        payload,
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        source="gui",
    )


def _chave(**overrides: object) -> PerformanceCacheKey:
    base = PerformanceCacheKey(
        schema_version=1,
        index="IFIX",
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        tickers=("HGLG11", "XPML11"),
        return_basis="total",
    )
    return replace(base, **overrides)


def _resultado() -> dict:
    return benchmark_para_dict(
        PerformanceBenchmark(
            benchmark="IFIX",
            tickers=(
                PerformanceTicker("XPML11", 1.25, 0.75, 0.5, 0, False),
                PerformanceTicker("HGLG11", -0.5, 0.75, -1.25, 12, True),
            ),
            index_available=True,
            return_basis="total",
        )
    )


class TestPerformanceSnapshotSQLite:
    def test_ida_e_volta_numerica_preserva_zero_e_ausencia(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        snapshot = _snapshot()
        assert repo.gravar_snapshot(snapshot) is True
        lido = repo.ler_snapshot()
        assert lido == snapshot
        ticker = lido["results"]["IFIX"]["tickers"][0]
        assert ticker["observations"] == 0
        assert ticker["ticker_return"] == 1.25
        assert lido["results"]["IFIX"]["tickers"][1]["suspicious_event"] is True
        assert lido["results"]["IFIX"]["tickers"][1]["observations"] == 12

    def test_snapshot_ausente_retorna_none(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        assert repo.ler_snapshot() is None

    def test_schema_divergente_tratado_como_ausente(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        assert repo.gravar_snapshot(_snapshot())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_snapshot SET schema_version = 99 WHERE id = 1"
            )
        assert repo.ler_snapshot() is None

    def test_registro_corrompido_tratado_como_ausente(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        assert repo.gravar_snapshot(_snapshot())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_snapshot_ticker "
                "SET ticker_return = 'texto-invalido'"
            )
        assert repo.ler_snapshot() is None

    def test_rejeita_texto_em_coluna_numerica(self, runtime):
        codec = PerformanceCodec()
        with pytest.raises(PersistenceDecimalError):
            codec.decode_real(
                "performance_snapshot_ticker", "ticker_return", "1.5"
            )

    def test_snapshot_invalido_nao_e_gravado(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        assert repo.gravar_snapshot({"results": "nao-dict"}) is False
        assert repo.ler_snapshot() is None

    def test_regravar_substitui_snapshot_sem_duplicar(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        assert repo.gravar_snapshot(_snapshot())
        atualizado = _snapshot()
        atualizado["source"] = "headless"
        assert repo.gravar_snapshot(atualizado)
        assert repo.ler_snapshot()["source"] == "headless"
        with runtime.manager.connection() as conn:
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM performance_snapshot"
                ).fetchone()[0]
                == 1
            )
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM performance_snapshot_ticker"
                ).fetchone()[0]
                == 2
            )


class TestPerformanceCacheSQLite:
    def test_reutiliza_pela_chave_logica(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        chave = _chave()
        repo.registrar_cache(chave, _resultado())
        assert repo.obter_cache(chave) == _resultado()

    def test_mudanca_de_parametro_invalida_chave(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        chave = _chave()
        repo.registrar_cache(chave, _resultado())
        assert repo.obter_cache(_chave(period_days=7)) is None
        assert repo.obter_cache(_chave(return_basis="price")) is None
        assert repo.obter_cache(_chave(tickers=("XPML11",))) is None

    def test_schema_divergente_do_registro_e_ausencia(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        chave = _chave()
        repo.registrar_cache(chave, _resultado())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_cache SET schema_version = 99"
            )
        assert repo.obter_cache(chave) is None

    def test_cache_corrompido_e_ausencia(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        chave = _chave()
        repo.registrar_cache(chave, _resultado())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_cache_ticker "
                "SET ticker_return = 'invalido'"
            )
        assert repo.obter_cache(chave) is None

    def test_regravar_mesma_chave_nao_duplica(self, runtime):
        repo = PerformanceRepository(runtime.manager)
        chave = _chave()
        repo.registrar_cache(chave, _resultado())
        repo.registrar_cache(chave, _resultado())
        with runtime.manager.connection() as conn:
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM performance_cache"
                ).fetchone()[0]
                == 1
            )
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM performance_cache_ticker"
                ).fetchone()[0]
                == 2
            )


class _FakeGate:
    def __init__(self, source: str) -> None:
        self.source = source

    def active_source(self, domain: str) -> str:
        assert domain == DOMINIO_PERFORMANCE
        return self.source


class TestPerformanceGate:
    def test_legado_antes_do_cutover(self, tmp_path, runtime):
        snap = _snapshot()
        legacy = JsonPerformanceSnapshotStore(cache_dir=tmp_path)
        legacy.gravar(snap)
        repo = PerformanceRepository(runtime.manager)
        gate = GatedPerformanceSnapshotStore(
            gate=_FakeGate("legacy"),
            legacy=legacy,
            sqlite=SQLitePerformanceSnapshotStore(repo),
        )
        assert gate.ler() == snap
        assert repo.ler_snapshot() is None

    def test_sqlite_apos_cutover_sem_ler_arquivo_legado(self, tmp_path, runtime):
        snap = _snapshot()
        legacy = JsonPerformanceSnapshotStore(cache_dir=tmp_path)
        legacy.gravar(snap)
        repo = PerformanceRepository(runtime.manager)
        gate = GatedPerformanceSnapshotStore(
            gate=_FakeGate("sqlite"),
            legacy=legacy,
            sqlite=SQLitePerformanceSnapshotStore(repo),
        )
        assert gate.ler() is None
        assert gate.gravar(snap) is True
        assert repo.ler_snapshot() == snap

    def test_cache_gateado_seleciona_fonte(self, tmp_path, runtime):
        repo = PerformanceRepository(runtime.manager)
        legacy = JsonPerformanceCache(cache_dir=tmp_path)
        sqlite = SQLitePerformanceCache(repo)
        legacy_gate = GatedPerformanceCache(
            gate=_FakeGate("legacy"), legacy=legacy, sqlite=sqlite
        )
        legacy_gate.registrar(_chave(), _resultado())
        assert legacy.obter(_chave()) == _resultado()
        assert repo.obter_cache(_chave()) is None
        sqlite_gate = GatedPerformanceCache(
            gate=_FakeGate("sqlite"), legacy=legacy, sqlite=sqlite
        )
        assert sqlite_gate.obter(_chave()) is None
        sqlite_gate.registrar(_chave(), _resultado())
        assert sqlite_gate.obter(_chave()) == _resultado()
