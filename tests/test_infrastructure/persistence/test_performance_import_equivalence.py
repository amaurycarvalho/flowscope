from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from flowscope.application.performance.modelos import (
    PerformanceBenchmark,
    PerformanceCacheKey,
    PerformanceTicker,
    benchmark_para_dict,
)
from flowscope.application.performance.snapshot import montar_snapshot
from flowscope.infrastructure.performance import (
    JsonPerformanceCache,
    JsonPerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.errors import PersistenceImportError
from flowscope.infrastructure.persistence.performance_equivalence import (
    PerformanceEquivalenceValidator,
)
from flowscope.infrastructure.persistence.performance_importers import (
    PerformanceLegacyImporter,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths


def _snapshot(source: str = "gui") -> dict:
    payload = {
        "benchmarks": ["IFIX"],
        "default": "IFIX",
        "ticker_types": {"XPML11": "FII"},
        "results": {
            "IFIX": benchmark_para_dict(
                PerformanceBenchmark(
                    benchmark="IFIX",
                    tickers=(
                        PerformanceTicker("XPML11", 1.5, 1.0, 0.5, 10, False),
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
        source=source,
        cached_at=datetime(2026, 1, 2, tzinfo=UTC),
    )


def _resultado(valor: float = 1.5) -> dict:
    return benchmark_para_dict(
        PerformanceBenchmark(
            benchmark="IFIX",
            tickers=(
                PerformanceTicker("XPML11", valor, 1.0, valor - 1.0, 10, False),
            ),
            return_basis="total",
        )
    )


def _chave(tickers: tuple[str, ...] = ("XPML11",)) -> PerformanceCacheKey:
    return PerformanceCacheKey(
        schema_version=1,
        index="IFIX",
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        tickers=tickers,
        return_basis="total",
    )


def _preparar_legado(base: Path) -> None:
    JsonPerformanceSnapshotStore(cache_dir=base).gravar(_snapshot())
    cache = JsonPerformanceCache(cache_dir=base)
    cache.registrar(_chave(), _resultado())
    cache.registrar(_chave(("HGLG11", "XPML11")), _resultado(2.0))


class TestPerformanceImport:
    def test_importa_snapshot_e_cache_e_fonte_intacta(self, paths, runtime):
        _preparar_legado(paths.legacy_root)
        arquivos_antes = {
            p: p.read_bytes()
            for p in (paths.legacy_root / "performance").glob("*.json")
        }
        repo = PerformanceRepository(runtime.manager)
        relatorios = PerformanceLegacyImporter(
            runtime.manager, paths, repo=repo
        ).importar()
        assert [r.dataset for r in relatorios] == [
            "performance_snapshot",
            "performance_cache",
        ]
        assert [r.status for r in relatorios] == ["completed", "completed"]
        assert repo.ler_snapshot() == _snapshot()
        assert repo.obter_cache(_chave()) == _resultado()
        assert repo.obter_cache(_chave(("HGLG11", "XPML11"))) == _resultado(2.0)
        assert {
            p: p.read_bytes()
            for p in (paths.legacy_root / "performance").glob("*.json")
        } == arquivos_antes

    def test_reexecucao_idempotente(self, paths, runtime):
        _preparar_legado(paths.legacy_root)
        repo = PerformanceRepository(runtime.manager)
        importador = PerformanceLegacyImporter(runtime.manager, paths, repo=repo)
        importador.importar()
        relatorios = importador.importar()
        assert all(r.records_ignored >= 1 for r in relatorios)
        assert all(r.records_inserted == 0 for r in relatorios)
        assert repo.ler_snapshot() == _snapshot()
        with runtime.manager.connection() as conn:
            assert (
                conn.execute("SELECT COUNT(*) FROM performance_cache").fetchone()[0]
                == 2
            )

    def test_retomada_apos_falha_sem_duplicar(self, paths, runtime):
        _preparar_legado(paths.legacy_root)

        class _FalhaNaSegunda(PerformanceRepository):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.chamadas = 0

            def registrar_cache_em(self, conn, chave, resultado):
                self.chamadas += 1
                if self.chamadas == 2:
                    raise PersistenceImportError("falha simulada no lote")
                super().registrar_cache_em(conn, chave, resultado)

        repo = _FalhaNaSegunda(runtime.manager)
        importador = PerformanceLegacyImporter(runtime.manager, paths, repo=repo)
        with pytest.raises(PersistenceImportError):
            importador.importar(batch_size=1)
        assert len(repo.listar_cache()) == 1
        relatorios = importador.importar(batch_size=1)
        assert repo.ler_snapshot() == _snapshot()
        assert len(repo.listar_cache()) == 2
        assert all(r.records_inserted <= 1 for r in relatorios)

    def test_snapshot_equivalente(self, paths, runtime):
        _preparar_legado(paths.legacy_root)
        repo = PerformanceRepository(runtime.manager)
        PerformanceLegacyImporter(runtime.manager, paths, repo=repo).importar()
        report = PerformanceEquivalenceValidator(repo, paths).validar()
        assert report.passed

    def test_divergencia_no_snapshot_bloqueia(self, paths, runtime):
        _preparar_legado(paths.legacy_root)
        repo = PerformanceRepository(runtime.manager)
        PerformanceLegacyImporter(runtime.manager, paths, repo=repo).importar()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_snapshot_ticker SET ticker_return = 9.9"
            )
        report = PerformanceEquivalenceValidator(repo, paths).validar()
        assert not report.passed
        assert any(
            check.name == "performance_snapshot_resultados"
            for check in report.failures
        )

    def test_divergencia_no_cache_bloqueia(self, paths, runtime):
        _preparar_legado(paths.legacy_root)
        repo = PerformanceRepository(runtime.manager)
        PerformanceLegacyImporter(runtime.manager, paths, repo=repo).importar()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_cache_ticker SET excess_pp = 99.0"
            )
        report = PerformanceEquivalenceValidator(repo, paths).validar()
        assert not report.passed
        assert any(
            check.name == "performance_cache_resultados"
            for check in report.failures
        )

    def test_ausencia_de_legado_passa(self, paths, runtime):
        repo = PerformanceRepository(runtime.manager)
        report = PerformanceEquivalenceValidator(repo, paths).validar()
        assert report.passed

    def test_data_paths_legacy_root_isolado(self, tmp_path):
        paths = DataPaths.for_injected_cache(tmp_path)
        assert paths.legacy_root == tmp_path

    def test_gateway_cutover_automatico_one_way_e_reexecucao(
        self, paths, runtime
    ):
        from flowscope.application.migrar_performance import (
            MigrarPerformanceUseCase,
        )
        from flowscope.infrastructure.persistence.cutover import (
            CutoverService,
        )
        from flowscope.infrastructure.persistence.performance_migration import (
            PerformanceMigrationService,
        )

        _preparar_legado(paths.legacy_root)
        servico = PerformanceMigrationService(
            runtime.manager, paths, runtime.backup
        )
        assert servico.active_source() == "legacy"
        servico.importar_legado()
        assert servico.validar_equivalencia().passed
        resultado = servico.executar_cutover()
        assert resultado["active_source"] == "sqlite"
        assert Path(str(resultado["backup_path"])).exists()
        assert servico.active_source() == "sqlite"
        reexec = MigrarPerformanceUseCase(servico).executar()
        assert reexec.reexecucao is True
        assert reexec.estado == "sqlite"
        backup = Path(str(resultado["backup_path"]))
        servico.executar_rollback()
        assert servico.active_source() == "sqlite"
        assert CutoverService(
            runtime.manager, paths, runtime.backup
        ).active_source("performance") == "sqlite"
        assert backup.exists()

    def test_gateway_validacao_reprovada_mantem_legacy(self, paths, runtime):
        from flowscope.infrastructure.persistence.errors import (
            PersistenceCutoverError,
        )
        from flowscope.infrastructure.persistence.performance_migration import (
            PerformanceMigrationService,
        )

        _preparar_legado(paths.legacy_root)
        servico = PerformanceMigrationService(
            runtime.manager, paths, runtime.backup
        )
        servico.importar_legado()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE performance_snapshot_ticker SET ticker_return = 77.0"
            )
        assert not servico.validar_equivalencia().passed
        with pytest.raises(PersistenceCutoverError):
            servico.executar_cutover()
        assert servico.active_source() == "legacy"
