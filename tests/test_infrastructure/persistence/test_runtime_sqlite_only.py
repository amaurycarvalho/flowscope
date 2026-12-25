from __future__ import annotations

import json
from datetime import UTC, date, datetime

from flowscope.application.performance.modelos import (
    PerformanceBenchmark,
    PerformanceCacheKey,
    PerformanceTicker,
    benchmark_para_dict,
)
from flowscope.application.performance.snapshot import montar_snapshot
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.performance import (
    JsonPerformanceCache,
    JsonPerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.cache_metadata_migration import (
    CacheMetadataMigrationService,
)
from flowscope.infrastructure.persistence.calendar_migration import (
    CalendarMigrationService,
)
from flowscope.infrastructure.persistence.performance_migration import (
    PerformanceMigrationService,
)
from flowscope.presentation import cli, cli_consultas, composicao


def _snapshot(valor: float = 1.5) -> dict:
    payload = {
        "benchmarks": ["IFIX"],
        "default": "IFIX",
        "ticker_types": {"XPML11": "FII"},
        "results": {
            "IFIX": benchmark_para_dict(
                PerformanceBenchmark(
                    benchmark="IFIX",
                    tickers=(
                        PerformanceTicker("XPML11", valor, 1.0, valor - 1.0, 10),
                    ),
                    return_basis="total",
                )
            )
        },
    }
    return montar_snapshot(
        payload,
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        source="gui",
        cached_at=datetime(2026, 1, 2, tzinfo=UTC),
    )


def _chave() -> PerformanceCacheKey:
    return PerformanceCacheKey(
        schema_version=1,
        index="IFIX",
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        tickers=("XPML11",),
        return_basis="total",
    )


def _resultado() -> dict:
    return benchmark_para_dict(
        PerformanceBenchmark(
            benchmark="IFIX",
            tickers=(
                PerformanceTicker("XPML11", 1.5, 1.0, 0.5, 10),
            ),
            return_basis="total",
        )
    )


def _ano_json() -> dict:
    return {
        "schema_version": 2,
        "year": 2026,
        "source": "ANBIMA",
        "source_url": "https://example.test",
        "fetched_at": "2026-01-01T00:00:00+00:00",
        "ttl_seconds": 3600,
        "published": True,
        "holidays": [
            {
                "date": "2026-01-01",
                "weekday": 3,
                "name": "Confraternização",
                "source": "ANBIMA",
            }
        ],
    }


def test_consumidores_leem_somente_sqlite_apos_cutover(
    tmp_path, monkeypatch, capsys
):
    cache = CacheManager(cache_dir=tmp_path)
    nucleo = composicao.montar_nucleo(cache)
    legacy_snapshot = JsonPerformanceSnapshotStore(cache_dir=tmp_path)
    legacy_snapshot.gravar(_snapshot())
    legacy_cache = JsonPerformanceCache(cache_dir=tmp_path)
    legacy_cache.registrar(_chave(), _resultado())
    cache.write_meta(
        "portfolio_IBOV",
        {
            "cached_at": "2026-01-01T00:00:00+00:00",
            "index": "IBOV",
            "tickers": ["A"],
        },
    )
    ano_path = tmp_path / "calendar" / "holidays" / "2026.json"
    ano_path.parent.mkdir(parents=True, exist_ok=True)
    ano_path.write_text(json.dumps(_ano_json()), encoding="utf-8")

    perf = PerformanceMigrationService(
        nucleo.persistence.manager,
        nucleo.persistence.paths,
        nucleo.persistence.backup,
        repo=nucleo.performance_repository,
    )
    perf.importar_legado()
    assert perf.validar_equivalencia().passed
    perf.executar_cutover()

    cal = CalendarMigrationService(
        nucleo.persistence.manager,
        nucleo.persistence.paths,
        nucleo.persistence.backup,
        repo=nucleo.calendar_repository,
    )
    cal.importar_legado()
    assert cal.validar_equivalencia().passed
    cal.executar_cutover()

    meta = CacheMetadataMigrationService(
        nucleo.persistence.manager,
        nucleo.persistence.paths,
        nucleo.persistence.backup,
        repo=nucleo.cache_metadata_repository,
    )
    meta.importar_legado()
    assert meta.validar_equivalencia().passed
    meta.executar_cutover()

    # Remove os arquivos legados: os consumidores devem continuar funcionando.
    legacy_snapshot.caminho.unlink()
    legacy_cache._path_for(_chave()).unlink()
    (tmp_path / "portfolio_IBOV.json").unlink()
    ano_path.unlink()

    assert nucleo.performance_snapshot_store.ler() == _snapshot()
    assert nucleo.performance_cache.obter(_chave()) == _resultado()
    assert nucleo.calendar.service.listar_ano(2026)["ano"] == 2026
    assert cache.read_meta("portfolio_IBOV")["tickers"] == ["A"]
    assert cli._ler_performance_snapshot(nucleo) == _snapshot()

    monkeypatch.setattr(composicao, "montar_nucleo", lambda: nucleo)
    cli_consultas.executar_exportar(
        __import__("argparse").Namespace(
            comando="exportar",
            recurso="performance",
            formato="json",
            benchmark=None,
            saida=None,
        )
    )
    exportado = json.loads(capsys.readouterr().out)
    assert "IFIX" in exportado["results"]

    core = cli.montar_core_navegacao()
    assert core.executar("existe", {"caminho": "/performance"}).dados is True

    # Escritas pós-cutover não recriam arquivos legados.
    novo = _snapshot(2.5)
    assert nucleo.performance_snapshot_store.gravar(novo) is True
    nucleo.performance_cache.registrar(_chave(), _resultado())
    cache.write_meta(
        "portfolio_NOVO",
        {"cached_at": "2026-01-01T00:00:00+00:00", "tickers": ["B"]},
    )
    calendario_repo = CalendarSQLiteRepository(
        nucleo.persistence.manager, nucleo.persistence.paths
    )
    assert not legacy_snapshot.caminho.exists()
    assert not (tmp_path / "portfolio_NOVO.json").exists()
    assert not ano_path.exists()
    assert not (tmp_path / "calendar" / "locks" / "calendar.lock").exists()
    assert calendario_repo.read(2026) is not None
