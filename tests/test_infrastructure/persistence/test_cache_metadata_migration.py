from __future__ import annotations

import json
from pathlib import Path

import pytest

from flowscope.application.migrar_cache_metadados import (
    MigrarCacheMetadadosUseCase,
)
from flowscope.domain.persistence import DOMINIO_CACHE_METADADOS
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.persistence.cache_estado_gate import (
    GatedCacheMetadataStore,
    LegacyCacheMetadataStore,
)
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)
from flowscope.infrastructure.persistence.cache_metadata_equivalence import (
    CacheMetadataEquivalenceValidator,
)
from flowscope.infrastructure.persistence.cache_metadata_importers import (
    CacheMetadataLegacyImporter,
)
from flowscope.infrastructure.persistence.cache_metadata_migration import (
    CacheMetadataMigrationService,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.errors import PersistenceCutoverError

_INSTANTE = "2026-01-01T00:00:00+00:00"


def _preparar_legado(base: Path) -> None:
    cache = CacheManager(cache_dir=base)
    cache.write_meta(
        "portfolio_IBOV",
        {
            "cached_at": _INSTANTE,
            "index": "IBOV",
            "tickers": ["A", "B"],
            "validators": {"etag": "v1"},
        },
    )
    cache.write_meta(
        "index_history_IBOV_2026",
        {
            "cached_at": _INSTANTE,
            "schema_version": 1,
            "index": "IBOV",
            "year": 2026,
            "values": [["2026-01-02", "1.0"]],
        },
    )
    cache.write_meta(
        "fund_identity_fresh_x_A",
        {"cached_at": _INSTANTE},
    )
    (base / "portfolio_corrupt.json").write_text("nao-e-json", encoding="utf-8")


class TestCacheMetadataImportEquivalence:
    def test_importa_frescor_payload_e_arquivo_preservado(
        self, runtime, paths
    ):
        _preparar_legado(paths.legacy_root)
        originais = {
            p.name: p.read_bytes() for p in paths.legacy_root.glob("*.json")
        }
        repo = CacheEstadoRepository(runtime.manager, paths.cache_dir)
        relatorios = CacheMetadataLegacyImporter(
            runtime.manager, paths, repo=repo
        ).importar()
        assert len(relatorios) == 1
        assert relatorios[0].records_inserted == 3
        assert relatorios[0].records_inconsistent == 1
        assert repo.read_meta("portfolio_IBOV") == {
            "cached_at": _INSTANTE,
            "index": "IBOV",
            "tickers": ["A", "B"],
            "validators": {"etag": "v1"},
        }
        assert repo.read_meta("fund_identity_fresh_x_A") == {
            "cached_at": _INSTANTE
        }
        assert {
            p.name: p.read_bytes() for p in paths.legacy_root.glob("*.json")
        } == originais
        assert list((paths.legacy_root / "cache_estado_payloads").iterdir())

    def test_reexecucao_idempotente(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        repo = CacheEstadoRepository(runtime.manager, paths.cache_dir)
        importador = CacheMetadataLegacyImporter(
            runtime.manager, paths, repo=repo
        )
        importador.importar()
        relatorios = importador.importar()
        assert relatorios[0].records_inserted == 0
        assert relatorios[0].records_ignored == 3
        assert repo.listar_chaves() == {
            "portfolio_IBOV",
            "index_history_IBOV_2026",
            "fund_identity_fresh_x_A",
        }

    def test_equivalencia_passa_e_divergencia_bloqueia(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        repo = CacheEstadoRepository(runtime.manager, paths.cache_dir)
        CacheMetadataLegacyImporter(
            runtime.manager, paths, repo=repo
        ).importar()
        assert CacheMetadataEquivalenceValidator(repo, paths).validar().passed
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE cache_estado SET ttl_seconds = 999 WHERE chave = ?",
                ("portfolio_IBOV",),
            )
        report = CacheMetadataEquivalenceValidator(repo, paths).validar()
        assert not report.passed
        assert any(
            check.name == "cache_metadados_frescor"
            for check in report.failures
        )

    def test_payload_divergente_reprova(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        repo = CacheEstadoRepository(runtime.manager, paths.cache_dir)
        CacheMetadataLegacyImporter(
            runtime.manager, paths, repo=repo
        ).importar()
        for arquivo in (paths.legacy_root / "cache_estado_payloads").iterdir():
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
            if "tickers" in dados:
                dados["tickers"] = ["ALTERADO"]
                arquivo.write_text(json.dumps(dados), encoding="utf-8")
        report = CacheMetadataEquivalenceValidator(repo, paths).validar()
        assert not report.passed
        assert any(
            check.name == "cache_metadados_payload"
            for check in report.failures
        )


class TestCacheMetadataMigrationGateway:
    def test_cutover_one_way_e_escrita_unica(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        servico = CacheMetadataMigrationService(
            runtime.manager, paths, runtime.backup
        )
        assert servico.active_source() == "legacy"
        servico.importar_legado()
        assert servico.validar_equivalencia().passed
        cutover = servico.executar_cutover()
        assert cutover["active_source"] == "sqlite"
        assert Path(str(cutover["backup_path"])).exists()
        assert servico.active_source() == "sqlite"
        reexecucao = MigrarCacheMetadadosUseCase(servico).executar()
        assert reexecucao.reexecucao is True
        servico.executar_rollback()
        assert servico.active_source() == "sqlite"

        gate = CutoverService(
            runtime.manager, paths, runtime.backup
        )
        manager = CacheManager(
            cache_dir=paths.legacy_root,
            metadata_store=GatedCacheMetadataStore(
                gate=gate,
                legacy=LegacyCacheMetadataStore(paths.legacy_root),
                sqlite=servico._repo,
            ),
        )
        manager.write_meta(
            "cvm_nova_chave",
            {"cached_at": _INSTANTE, "dado": 1},
        )
        assert not (paths.legacy_root / "cvm_nova_chave.json").exists()
        assert manager.read_meta("cvm_nova_chave") == {
            "cached_at": _INSTANTE,
            "dado": 1,
        }
        (paths.legacy_root / "portfolio_IBOV.json").unlink()
        assert manager.read_meta("portfolio_IBOV") == {
            "cached_at": _INSTANTE,
            "index": "IBOV",
            "tickers": ["A", "B"],
            "validators": {"etag": "v1"},
        }

    def test_validacao_reprovada_mantem_legacy(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        servico = CacheMetadataMigrationService(
            runtime.manager, paths, runtime.backup
        )
        servico.importar_legado()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE cache_estado SET ttl_seconds = 1 WHERE chave = ?",
                ("portfolio_IBOV",),
            )
        assert not servico.validar_equivalencia().passed
        with pytest.raises(PersistenceCutoverError):
            servico.executar_cutover()
        assert servico.active_source() == "legacy"
        assert DOMINIO_CACHE_METADADOS == "cache_metadados"
