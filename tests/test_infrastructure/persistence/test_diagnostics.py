from __future__ import annotations

import logging
import sqlite3
from types import SimpleNamespace

import pytest

from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.persistence.bootstrap import (
    PersistenceRuntime,
    initialize_persistence,
)
from flowscope.infrastructure.persistence.diagnostics import (
    PersistenceDiagnostics,
)
from flowscope.infrastructure.persistence.errors import PersistenceMigrationError
from flowscope.infrastructure.persistence.migrations.runner import Migration
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.security import DBCONFIG_ESPERADO, LIMITES_PADRAO
from flowscope.presentation.composicao import montar_nucleo


class TestDiagnostico:
    def test_snapshot_completo(self, runtime: PersistenceRuntime):
        snapshot = runtime.diagnostics.snapshot()
        assert snapshot.sqlite_version == sqlite3.sqlite_version
        assert snapshot.python_version
        assert snapshot.database_path == str(runtime.paths.db_path)
        assert snapshot.extension_loading_enabled is False
        assert snapshot.unavailable == ()
        assert set(snapshot.dbconfig) == set(DBCONFIG_ESPERADO)
        for opcao, desejado in DBCONFIG_ESPERADO.items():
            registro = snapshot.dbconfig[opcao]
            assert registro["available"] is True
            assert registro["effective"] is desejado
        assert snapshot.limits == LIMITES_PADRAO
        assert set(snapshot.capabilities) >= {
            "fts3",
            "fts4",
            "fts5",
            "rtree",
            "soundex",
            "dbstat",
        }
        assert all(isinstance(valor, bool) for valor in snapshot.capabilities.values())

    def test_opcao_indisponivel_aparece_no_diagnostico(self, runtime):
        atributos = {
            nome: getattr(sqlite3, nome)
            for nome in dir(sqlite3)
            if nome.startswith(("SQLITE_DBCONFIG", "SQLITE_LIMIT"))
            and nome != "SQLITE_DBCONFIG_ENABLE_FTS3_TOKENIZER"
        }
        fake = SimpleNamespace(**atributos)
        snapshot = PersistenceDiagnostics(
            runtime.manager, sqlite_module=fake
        ).snapshot()
        assert "ENABLE_FTS3_TOKENIZER" in snapshot.unavailable
        assert snapshot.dbconfig["ENABLE_FTS3_TOKENIZER"]["available"] is False
        assert snapshot.dbconfig["DEFENSIVE"]["effective"] is True

    def test_log_de_arranque(self, runtime, caplog):
        logger = logging.getLogger("test.persistence.diag")
        with caplog.at_level(logging.INFO, logger="test.persistence.diag"):
            runtime.diagnostics.log_startup(logger=logger)
        assert any("Persistência SQLite" in rec.message for rec in caplog.records)


class TestBootstrap:
    def test_banco_vazio_inicializado_com_schema_reconhecido(self, paths):
        runtime = initialize_persistence(paths, app_version="1.0")
        assert paths.db_path.exists()
        assert runtime.schema_version == 18
        with runtime.manager.connection() as conn:
            migracoes = conn.execute(
                "SELECT id FROM schema_migrations ORDER BY version"
            ).fetchall()
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert [linha[0] for linha in migracoes] == [
            "0001_import_control",
            "0002_cutover_state",
            "0003_market_instruments",
            "0004_market_quotes",
            "0005_market_snapshots",
            "0006_market_proventos",
            "0007_fundamental_observations",
            "0008_direitos_obrigacoes_snapshots",
            "0009_analytics_snapshots",
            "0010_analytics_results",
            "0011_documentos_noticias",
            "0012_documentos_noticias_fts",
            "0013_mapa_mental_qualitativas",
            "0014_performance_snapshots",
            "0015_calendar",
            "0016_cache_estado",
            "0017_housekeeping",
            "0018_maintenance_runs",
        ]
        assert "cutover_state" in tabelas
        assert "import_runs" in tabelas

    def test_reexecucao_nao_reabre_migracoes(self, paths):
        primeiro = initialize_persistence(paths)
        backups_antes = list(paths.backups_dir.glob("flowscope-*.db"))
        segundo = initialize_persistence(paths)
        backups_depois = list(paths.backups_dir.glob("flowscope-*.db"))
        assert primeiro.schema_version == segundo.schema_version == 18
        assert backups_depois == backups_antes

    def test_migracao_invalida_interrompe_com_diagnostico(self, tmp_path, caplog):
        paths = DataPaths.for_injected_cache(tmp_path)
        invalida = Migration(
            "0001_invalida",
            1,
            "quebrada",
            "CREATE TABLE parcial (id INTEGER PRIMARY KEY); ISTO NAO E SQL;",
        )
        logger = logging.getLogger("test.persistence.bootstrap")
        with caplog.at_level(logging.ERROR, logger="test.persistence.bootstrap"):
            with pytest.raises(PersistenceMigrationError):
                initialize_persistence(
                    paths,
                    migrations=[invalida],
                    logger=logger,
                )
        assert any(
            "Inicialização da persistência interrompida" in rec.message
            for rec in caplog.records
        )
        from flowscope.infrastructure.persistence.database import DatabaseManager

        manager = DatabaseManager(paths.db_path)
        with manager.connection() as conn:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert "parcial" not in tabelas

    def test_montar_nucleo_inicializa_persistencia_isolada(self, tmp_path):
        nucleo = montar_nucleo(CacheManager(cache_dir=tmp_path))
        runtime = nucleo.persistence
        assert runtime.paths.data_dir.is_relative_to(tmp_path)
        assert runtime.paths.db_path.exists()
        assert runtime.schema_version == 18
        assert runtime.paths.legacy_root == tmp_path
        with runtime.manager.connection() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM schema_migrations"
            ).fetchone()[0] == 18

    def test_montar_nucleo_interrompe_com_migracao_invalida(self, tmp_path):
        invalida = Migration(
            "0001_invalida",
            1,
            "quebrada",
            "ISTO NAO E SQL;",
        )
        with pytest.raises(PersistenceMigrationError):
            montar_nucleo(
                CacheManager(cache_dir=tmp_path),
                migrations=[invalida],
            )
        from flowscope.infrastructure.persistence.database import DatabaseManager

        manager = DatabaseManager(tmp_path / "flowscope-data" / "flowscope.db")
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0
