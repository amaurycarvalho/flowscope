from __future__ import annotations

import sqlite3

import pytest

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError
from flowscope.infrastructure.persistence.security import (
    DBCONFIG_ESPERADO,
    LIMITES_PADRAO,
    apply_security_config,
    config_is_effective,
)


class TestConfiguracaoSeguranca:
    def test_valores_efetivos_apos_configuracao(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.connection() as conn:
            resultado = apply_security_config(conn)
        assert config_is_effective(resultado)
        assert resultado.effective_value("ENABLE_LOAD_EXTENSION") is False
        assert resultado.effective_value("DEFENSIVE") is True
        assert resultado.effective_value("TRUSTED_SCHEMA") is False
        assert resultado.effective_value("ENABLE_FTS3_TOKENIZER") is False
        assert resultado.effective_value("DQS_DDL") is False
        assert resultado.effective_value("DQS_DML") is False
        assert resultado.pragmas["trusted_schema"] == 0
        assert resultado.pragmas["foreign_keys"] == 1
        assert resultado.extension_loading_enabled is False
        assert resultado.unavailable == ()

    def test_carregamento_de_extensao_rejeitado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.connection() as conn:
            with pytest.raises(sqlite3.OperationalError, match="not authorized"):
                conn.load_extension("/tmp/nao-existe.so")
            with pytest.raises(sqlite3.OperationalError, match="not authorized"):
                conn.execute("SELECT load_extension('/tmp/nao-existe.so')")

    def test_chave_estrangeira_ativa(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.write_transaction() as conn:
            conn.execute("CREATE TABLE pai (id INTEGER PRIMARY KEY)")
            conn.execute(
                "CREATE TABLE filho ("
                "id INTEGER PRIMARY KEY, "
                "pai_id INTEGER REFERENCES pai(id))"
            )
        with pytest.raises(PersistenceError):
            with manager.write_transaction() as conn:
                conn.execute("INSERT INTO filho (pai_id) VALUES (99)")

    def test_opcao_indisponivel_registrada_sem_bloquear(self):
        class FakeSqlite:
            SQLITE_DBCONFIG_DEFENSIVE = sqlite3.SQLITE_DBCONFIG_DEFENSIVE

        conn = sqlite3.connect(":memory:")
        try:
            resultado = apply_security_config(conn, sqlite_module=FakeSqlite)
        finally:
            conn.close()
        assert "ENABLE_LOAD_EXTENSION" in resultado.unavailable
        assert resultado.dbconfig["DEFENSIVE"]["available"] is True
        assert resultado.dbconfig["ENABLE_LOAD_EXTENSION"]["available"] is False
        assert resultado.effective_value("ENABLE_LOAD_EXTENSION") is None

    def test_diagnostico_nao_exige_todas_opcoes(self):
        class FakeSqlite:
            pass

        conn = sqlite3.connect(":memory:")
        try:
            resultado = apply_security_config(conn, sqlite_module=FakeSqlite)
        finally:
            conn.close()
        assert set(DBCONFIG_ESPERADO).issubset(set(resultado.unavailable))


class TestLimites:
    def test_valores_efetivos_dos_limites(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.connection() as conn:
            resultado = apply_security_config(conn)
        assert resultado.limits == LIMITES_PADRAO

    def test_attach_bloqueado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.connection() as conn:
            with pytest.raises(sqlite3.OperationalError):
                conn.execute("ATTACH DATABASE ':memory:' AS outro")

    def test_sql_acima_do_limite_rejeitado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        sql = "SELECT 1 -- " + ("x" * (1024 * 1024 + 10))
        with pytest.raises(PersistenceError):
            with manager.connection() as conn:
                conn.execute(sql)

    def test_valor_acima_do_limite_rejeitado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.write_transaction() as conn:
            conn.execute("CREATE TABLE t (valor TEXT)")
        limitado = DatabaseManager(tmp_path / "f.db", limits={"LENGTH": 64})
        with pytest.raises(PersistenceError):
            with limitado.write_transaction() as conn:
                conn.execute("INSERT INTO t (valor) VALUES (?)", ("x" * 200,))

    def test_migracoes_transacoes_backup_com_limites(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, valor TEXT)")
            conn.execute("INSERT INTO t (valor) VALUES ('ok')")
        info = runtime.backup.create_backup(label="limites")
        assert info.path.exists()
        assert runtime.integrity.check().ok is True
