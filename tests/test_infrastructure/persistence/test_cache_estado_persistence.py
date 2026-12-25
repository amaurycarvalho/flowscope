from __future__ import annotations

from pathlib import Path

import pytest

from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.conditional_cache import ConditionalCache
from flowscope.infrastructure.persistence.cache_estado_gate import (
    GatedCacheMetadataStore,
    LegacyCacheMetadataStore,
)
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)
from flowscope.infrastructure.persistence.errors import PersistenceError


def _repo(runtime, tmp_path):
    return CacheEstadoRepository(runtime.manager, tmp_path)


class _Gate:
    def __init__(self, source: str) -> None:
        self.source = source

    def active_source(self, domain: str) -> str:
        assert domain == "cache_metadados"
        return self.source


class TestCacheEstadoRepository:
    def test_ida_e_volta_preserva_frescor_validadores_e_payload(
        self, runtime, tmp_path
    ):
        repo = _repo(runtime, tmp_path)
        dados = {
            "cached_at": "2026-01-01T00:00:00+00:00",
            "fetched_at": "2026-01-01T00:00:00+00:00",
            "revalidated_at": "2026-01-02T00:00:00+00:00",
            "parser_version": "v2",
            "schema_version": 3,
            "ttl_seconds": 3600,
            "retention_days": 30,
            "validators": {"etag": "abc", "last_modified": "x"},
            "payload": {"tickers": ["A", "B"]},
        }
        repo.write_meta("portfolio_IBOV", dados)
        assert repo.read_meta("portfolio_IBOV") == dados
        assert (tmp_path / "cache_estado_payloads").is_dir()
        assert any((tmp_path / "cache_estado_payloads").iterdir())

    def test_metadado_somente_sem_payload(self, runtime, tmp_path):
        repo = _repo(runtime, tmp_path)
        dados = {"cached_at": "2026-01-01T00:00:00+00:00", "ticker": "A"}
        repo.write_meta("fund_identity_fresh_x_A", dados)
        assert repo.read_meta("fund_identity_fresh_x_A") == dados

    def test_payload_ausente_tratado_como_cache_miss(self, runtime, tmp_path):
        repo = _repo(runtime, tmp_path)
        repo.write_meta(
            "index_history_IBOV_2026",
            {"cached_at": "2026-01-01T00:00:00+00:00", "values": [["2026-01-02", "1"]]},
        )
        for arquivo in (tmp_path / "cache_estado_payloads").iterdir():
            arquivo.unlink()
        assert repo.read_meta("index_history_IBOV_2026") is None

    def test_chave_versionada_e_distinta(self, runtime, tmp_path):
        repo = _repo(runtime, tmp_path)
        repo.write_meta("codecvm_v1", {"cached_at": "2026-01-01T00:00:00+00:00"})
        repo.write_meta("codecvm_v2", {"cached_at": "2026-01-01T00:00:00+00:00"})
        assert repo.read_meta("codecvm_v1") is not None
        assert repo.read_meta("codecvm_v2") is not None
        assert repo.listar_chaves() == {"codecvm_v1", "codecvm_v2"}

    def test_invalidate_remove_metadado_e_payload(self, runtime, tmp_path):
        repo = _repo(runtime, tmp_path)
        repo.write_meta(
            "portfolio_IBOV",
            {"cached_at": "2026-01-01T00:00:00+00:00", "tickers": ["A"]},
        )
        payloads = list((tmp_path / "cache_estado_payloads").iterdir())
        assert payloads
        repo.invalidate("portfolio_IBOV")
        assert repo.read_meta("portfolio_IBOV") is None
        assert not payloads[0].exists()

    def test_falha_no_upsert_preserva_registro_valido_anterior(
        self, runtime, tmp_path, monkeypatch
    ):
        repo = _repo(runtime, tmp_path)
        original = {
            "cached_at": "2026-01-01T00:00:00+00:00",
            "values": ["antigo"],
        }
        repo.write_meta("portfolio_IBOV", original)

        def falha(*args, **kwargs):
            raise PersistenceError("falha simulada")

        monkeypatch.setattr(repo, "_upsert_em", falha)
        with pytest.raises(PersistenceError):
            repo.write_meta(
                "portfolio_IBOV",
                {"cached_at": "2026-02-01T00:00:00+00:00", "values": ["novo"]},
            )
        monkeypatch.undo()
        assert repo.read_meta("portfolio_IBOV") == original
        assert len(list((tmp_path / "cache_estado_payloads").iterdir())) == 1

    def test_campos_derivados_de_dominio_e_dataset(self, runtime, tmp_path):
        repo = _repo(runtime, tmp_path)
        repo.write_meta(
            "portfolio_IBOV", {"cached_at": "2026-01-01T00:00:00+00:00"}
        )
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT dominio, dataset FROM cache_estado WHERE chave = ?",
                ("portfolio_IBOV",),
            ).fetchone()
        assert linha == ("mercado", "portfolio")


class TestCacheManagerMetadataIntegration:
    def test_gate_legado_escreve_json_e_sqlite_so_no_banco(
        self, runtime, tmp_path
    ):
        legacy = LegacyCacheMetadataStore(tmp_path)
        sqlite = _repo(runtime, tmp_path)
        manager_legado = CacheManager(
            cache_dir=tmp_path,
            metadata_store=GatedCacheMetadataStore(
                gate=_Gate("legacy"), legacy=legacy, sqlite=sqlite
            ),
        )
        manager_legado.write_meta(
            "portfolio_IBOV",
            {"cached_at": "2026-01-01T00:00:00+00:00", "tickers": ["A"]},
        )
        assert (tmp_path / "portfolio_IBOV.json").exists()
        assert sqlite.read_meta("portfolio_IBOV") is None

        manager_sqlite = CacheManager(
            cache_dir=tmp_path,
            metadata_store=GatedCacheMetadataStore(
                gate=_Gate("sqlite"), legacy=legacy, sqlite=sqlite
            ),
        )
        assert manager_sqlite.read_meta("portfolio_IBOV") is None
        manager_sqlite.write_meta(
            "portfolio_IBOV",
            {"cached_at": "2026-01-01T00:00:00+00:00", "tickers": ["B"]},
        )
        assert manager_sqlite.read_meta("portfolio_IBOV") == {
            "cached_at": "2026-01-01T00:00:00+00:00",
            "tickers": ["B"],
        }
        assert (tmp_path / "portfolio_IBOV.json").read_text(encoding="utf-8")

    def test_get_or_fetch_usa_metadados_gateados_e_nao_cria_json(
        self, runtime, tmp_path
    ):
        legacy = LegacyCacheMetadataStore(tmp_path)
        sqlite = _repo(runtime, tmp_path)
        manager = CacheManager(
            cache_dir=tmp_path,
            metadata_store=GatedCacheMetadataStore(
                gate=_Gate("sqlite"), legacy=legacy, sqlite=sqlite
            ),
        )
        chamadas = {"n": 0}

        def fetch():
            chamadas["n"] += 1
            return {"dados": [1, 2, 3]}

        primeiro = manager.get_or_fetch("cvm_dados", ttl_days=7, fetch_fn=fetch)
        segundo = manager.get_or_fetch("cvm_dados", ttl_days=7, fetch_fn=fetch)
        assert primeiro == segundo
        assert chamadas["n"] == 1
        assert not (tmp_path / "cvm_dados.json").exists()

    def test_conditional_cache_roundtrip_com_sqlite(self, runtime, tmp_path):
        legacy = LegacyCacheMetadataStore(tmp_path)
        sqlite = _repo(runtime, tmp_path)
        manager = CacheManager(
            cache_dir=tmp_path,
            metadata_store=GatedCacheMetadataStore(
                gate=_Gate("sqlite"), legacy=legacy, sqlite=sqlite
            ),
        )
        cache = ConditionalCache(cache=manager)
        fetch_count = {"n": 0}

        def fetch():
            from flowscope.infrastructure.conditional_cache_types import Fetched

            fetch_count["n"] += 1
            return Fetched({"valor": 1}, {"etag": "x"})

        from datetime import timedelta

        r1 = cache.get_or_revalidate(
            "fundamentus_teste", fetch=fetch, freshness=timedelta(hours=1)
        )
        r2 = cache.get_or_revalidate(
            "fundamentus_teste", fetch=fetch, freshness=timedelta(hours=1)
        )
        assert r1.value == r2.value == {"valor": 1}
        assert fetch_count["n"] == 1
        assert not (tmp_path / "fundamentus_teste.json").exists()
