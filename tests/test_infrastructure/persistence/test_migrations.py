from __future__ import annotations

from flowscope.infrastructure.persistence.backup import BackupService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceMigrationError
from flowscope.infrastructure.persistence.migrations.definitions import (
    default_migrations,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    Migration,
    MigrationRunner,
)
from flowscope.infrastructure.persistence.schema_meta import read_schema_version

import pytest


class TestMigrationRunner:
    def test_banco_vazio_aplica_todas_em_ordem_e_registra(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        runner = MigrationRunner(manager, default_migrations(), app_version="1.2.3")
        esperadas = [m.id for m in default_migrations()]
        aplicadas = runner.run()
        assert list(aplicadas) == esperadas
        with manager.connection() as conn:
            linhas = conn.execute(
                "SELECT id, version, checksum, applied_at, app_version "
                "FROM schema_migrations ORDER BY version"
            ).fetchall()
        assert [linha[0] for linha in linhas] == esperadas
        assert [linha[1] for linha in linhas] == list(
            range(1, len(esperadas) + 1)
        )
        assert all(linha[2] for linha in linhas)
        assert all(linha[3] for linha in linhas)
        assert all(linha[4] == "1.2.3" for linha in linhas)

    def test_reexecucao_idempotente(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        runner = MigrationRunner(manager, default_migrations())
        assert runner.run()
        assert runner.run() == ()
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == len(
                default_migrations()
            )

    def test_atualizacao_de_versao_anterior_preserva_dados(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        m1 = Migration("m1", 1, "cria dados", "CREATE TABLE dados (id INTEGER PRIMARY KEY, valor TEXT)")
        m2 = Migration("m2", 2, "adiciona extra", "ALTER TABLE dados ADD COLUMN extra TEXT")
        MigrationRunner(manager, [m1]).run()
        with manager.write_transaction() as conn:
            conn.execute("INSERT INTO dados (valor) VALUES ('mantido')")
        aplicadas = MigrationRunner(manager, [m2, m1]).run()
        assert aplicadas == ("m2",)
        with manager.connection() as conn:
            linha = conn.execute("SELECT valor, extra FROM dados").fetchone()
            versao = read_schema_version(conn)
        assert linha == ("mantido", None)
        assert versao == 2

    def test_migracao_invalida_faz_rollback_e_para(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        m1 = Migration("m1", 1, "ok", "CREATE TABLE t1 (id INTEGER PRIMARY KEY)")
        m2 = Migration(
            "m2",
            2,
            "invalida",
            "CREATE TABLE parcial (id INTEGER PRIMARY KEY); ISTO NAO E SQL;",
        )
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(manager, [m1, m2]).run()
        with manager.connection() as conn:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            migracoes = [
                linha[0]
                for linha in conn.execute("SELECT id FROM schema_migrations")
            ]
        assert "t1" in tabelas
        assert "parcial" not in tabelas
        assert migracoes == ["m1"]

    def test_checksum_divergente_falha_seguro(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        original = Migration("m1", 1, "v1", "CREATE TABLE t (id INTEGER)")
        MigrationRunner(manager, [original]).run()
        alterada = Migration("m1", 1, "v1", "CREATE TABLE t (id INTEGER, x TEXT)")
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(manager, [alterada]).run()
        with manager.connection() as conn:
            colunas = [
                linha[1] for linha in conn.execute("PRAGMA table_info(t)").fetchall()
            ]
        assert colunas == ["id"]

    def test_migracao_aplicada_nao_e_reexecutada_nem_alterada_silenciosamente(
        self, tmp_path
    ):
        manager = DatabaseManager(tmp_path / "f.db")
        m1 = Migration(
            "m1",
            1,
            "log",
            "CREATE TABLE log (id INTEGER PRIMARY KEY, marca TEXT);"
            "INSERT INTO log (marca) VALUES ('aplicada');",
        )
        runner = MigrationRunner(manager, [m1])
        assert runner.run() == ("m1",)
        assert runner.run() == ()
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM log").fetchone()[0] == 1

    def test_migracoes_duplicadas_rejeitadas(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(
                manager,
                [
                    Migration("a", 1, "a", "SELECT 1"),
                    Migration("a", 2, "b", "SELECT 2"),
                ],
            )
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(
                manager,
                [
                    Migration("a", 1, "a", "SELECT 1"),
                    Migration("b", 1, "b", "SELECT 2"),
                ],
            )

    def test_backup_automatico_antes_de_migracoes_pendentes(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        sistemas = tmp_path
        from flowscope.infrastructure.persistence.paths import DataPaths

        paths = DataPaths.for_injected_cache(sistemas)
        paths.backups_dir.mkdir(parents=True, exist_ok=True)
        m1 = Migration("m1", 1, "base", "CREATE TABLE dados (id INTEGER)")
        m2 = Migration("m2", 2, "extra", "CREATE TABLE extra (id INTEGER)")
        MigrationRunner(manager, [m1]).run()
        backup = BackupService(
            manager,
            paths,
            retention_count=10,
            expected_schema_version=2,
        )
        MigrationRunner(manager, [m1, m2], backup_service=backup).run()
        arquivos = list(paths.backups_dir.glob("flowscope-*pre-migration.db"))
        assert len(arquivos) == 1
        with manager.open_isolated(arquivos[0]) as conn:
            assert read_schema_version(conn) == 1

    def test_upgrade_0017_para_0018_cria_journal_e_preserva_dados(self, tmp_path):
        todas = default_migrations()
        ate_0017 = tuple(m for m in todas if m.version <= 17)
        assert [m.id for m in todas][-1] == "0018_maintenance_runs"
        manager = DatabaseManager(tmp_path / "f.db")
        MigrationRunner(manager, ate_0017).run()
        with manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO cutover_state "
                "(domain, legacy_source, active_source, updated_at) "
                "VALUES ('mercado', 'legado', 'sqlite', '2026-01-01')"
            )
        aplicadas = MigrationRunner(manager, todas).run()
        assert aplicadas == ("0018_maintenance_runs",)
        with manager.connection() as conn:
            assert read_schema_version(conn) == 18
            assert conn.execute(
                "SELECT COUNT(*) FROM maintenance_runs"
            ).fetchone()[0] == 0
            assert conn.execute(
                "SELECT active_source FROM cutover_state WHERE domain = 'mercado'"
            ).fetchone()[0] == "sqlite"
        assert MigrationRunner(manager, todas).run() == ()

    def test_checksum_divergente_de_0018_falha_seguro(self, tmp_path):
        from flowscope.infrastructure.persistence.migrations.definitions import (
            MIGRATION_MAINTENANCE_RUNS,
        )

        manager = DatabaseManager(tmp_path / "f.db")
        MigrationRunner(manager, default_migrations()).run()
        alterada = Migration(
            id=MIGRATION_MAINTENANCE_RUNS.id,
            version=MIGRATION_MAINTENANCE_RUNS.version,
            description=MIGRATION_MAINTENANCE_RUNS.description,
            sql=MIGRATION_MAINTENANCE_RUNS.sql + "\n-- divergente",
        )
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(manager, [alterada]).run()

    def test_rollback_de_0018_invalida_nao_deixa_tabela_parcial(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        ate_0017 = tuple(m for m in default_migrations() if m.version <= 17)
        MigrationRunner(manager, ate_0017).run()
        quebrada = Migration(
            id="0018_maintenance_runs",
            version=18,
            description="quebrada",
            sql=(
                "CREATE TABLE maintenance_runs (id INTEGER PRIMARY KEY);"
                "ISTO NAO E SQL;"
            ),
        )
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(manager, (*ate_0017, quebrada)).run()
        with manager.connection() as conn:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            versao = read_schema_version(conn)
        assert "maintenance_runs" not in tabelas
        assert versao == 17

    def test_migracoes_criam_tabelas_de_infraestrutura_e_mercado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        MigrationRunner(manager, default_migrations()).run()
        with manager.connection() as conn:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert tabelas == {
            "schema_migrations",
            "import_runs",
            "import_items",
            "cutover_state",
            "instrumento",
            "instrumento_alias",
            "arquivo_mercado_b3",
            "cotacao_diaria",
            "indice_carteira_snapshot",
            "indice_carteira_item",
            "listagem_fundos_snapshot",
            "listagem_fundos_item",
            "indice_fechamento",
            "short_interest",
            "provento",
            "provento_evidencia",
            "fundamento_observacao",
            "direitos_obrigacoes_snapshot",
            "snapshot_analitico",
            "analise_resultado",
            "documento",
            "documento_conteudo",
            "documento_texto",
            "documento_resumo",
            "documento_hash_registro",
            "documento_url_registro",
            "noticias_indice_marcador",
            "guidance_avaliacao",
            "direitos_obrigacoes_inferencia",
            "direitos_obrigacoes_inferencia_cabecalho",
            "documento_vinculo",
            "documento_busca",
            "documento_busca_fts",
            "documento_busca_fts_data",
            "documento_busca_fts_idx",
            "documento_busca_fts_docsize",
            "documento_busca_fts_config",
            "mapa_mental",
            "mapa_mental_fonte",
            "mapa_mental_elemento",
            "mapa_mental_relacao",
            "mapa_mental_evidencia",
            "mapa_mental_questao",
            "mapa_mental_evolucao",
            "avaliacao_qualitativa",
            "avaliacao_qualitativa_evidencia",
            "performance_snapshot",
            "performance_snapshot_benchmark",
            "performance_snapshot_ticker",
            "performance_cache",
            "performance_cache_ticker",
            "calendario_ano",
            "calendario_feriado",
            "cache_estado",
            "housekeeping_runs",
            "housekeeping_items",
            "maintenance_runs",
            "sqlite_sequence",
        }
