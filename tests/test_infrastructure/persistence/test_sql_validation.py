from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

import pytest

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.sql import (
    IdentifierAllowlist,
    execute,
    fetch_all,
    resolve_identifier,
)
from flowscope.infrastructure.persistence.validation import (
    validate_date_value,
    validate_decimal_value,
    validate_external_record,
    validate_sqlite_candidate,
)


class TestSqlParametrizado:
    def test_texto_malicioso_permanece_dado_comum(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.write_transaction() as conn:
            conn.execute("CREATE TABLE itens (id INTEGER PRIMARY KEY, valor TEXT)")
            execute(
                conn,
                "INSERT INTO itens (valor) VALUES (?)",
                ('"; DROP TABLE itens; --',),
            )
        with manager.connection() as conn:
            linhas = fetch_all(
                conn, "SELECT valor FROM itens WHERE valor = ?", ('"; DROP TABLE itens; --',)
            )
            total = conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0]
        assert linhas == [('"; DROP TABLE itens; --',)]
        assert total == 1

    def test_allowlist_rejeita_identificador_fora(self):
        assert resolve_identifier("valor", ["valor", "id"]) == "valor"
        with pytest.raises(PersistenceValidationError):
            resolve_identifier("valor; DROP TABLE itens", ["valor"])
        with pytest.raises(PersistenceValidationError):
            resolve_identifier("desconhecido", ["valor"])
        with pytest.raises(PersistenceValidationError):
            IdentifierAllowlist(["1invalido"])

    def test_sql_vazio_rejeitado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "f.db")
        with manager.connection() as conn:
            with pytest.raises(PersistenceValidationError):
                execute(conn, "   ")


class TestValidacaoEntradasExternas:
    def test_registro_valido_normaliza_data_e_decimal(self):
        resultado = validate_external_record(
            {
                "ticker": "PETR4",
                "data": "2026-06-25",
                "valor": "28.50",
                "tipo": "acao",
            },
            required=("ticker", "data", "valor"),
            types={"ticker": str, "tipo": str},
            dates=("data",),
            decimals=("valor",),
            max_sizes={"ticker": 10},
        )
        assert resultado["data"] == date(2026, 6, 25)
        assert resultado["valor"] == Decimal("28.50")

    @pytest.mark.parametrize(
        "registro",
        [
            ["nao-e-mapping"],
            {"ticker": "PETR4"},
            {"ticker": 123, "data": "2026-06-25", "valor": "1"},
            {"ticker": "PETR4", "data": "data-invalida", "valor": "1"},
            {"ticker": "PETR4", "data": "2026-06-25", "valor": "NaN"},
            {"ticker": "PETR4", "data": "2026-06-25", "valor": 1.5},
            {"ticker": "X" * 50, "data": "2026-06-25", "valor": "1"},
        ],
    )
    def test_registro_malformado_rejeitado(self, registro):
        with pytest.raises(PersistenceValidationError):
            validate_external_record(
                registro,
                required=("ticker", "data", "valor"),
                types={"ticker": str},
                dates=("data",),
                decimals=("valor",),
                max_sizes={"ticker": 10},
            )

    def test_validadores_isolados(self):
        assert validate_date_value("2026-06-25") == date(2026, 6, 25)
        with pytest.raises(PersistenceValidationError):
            validate_date_value("2026-13-40")
        assert validate_decimal_value("1.25") == Decimal("1.25")
        with pytest.raises(PersistenceValidationError):
            validate_decimal_value(float("1.2"))

    def test_tamanho_maximo_excedido(self):
        with pytest.raises(PersistenceValidationError):
            validate_external_record(
                {"texto": "x" * 100},
                max_sizes={"texto": 10},
            )


class TestArquivoSqliteExterno:
    def test_arquivo_externo_valido_validado_isoladamente(self, tmp_path):
        manager = DatabaseManager(tmp_path / "principal.db")
        externo = tmp_path / "externo.db"
        conexao = sqlite3.connect(externo)
        try:
            conexao.execute(
                "CREATE TABLE schema_migrations ("
                "id TEXT PRIMARY KEY, version INTEGER NOT NULL UNIQUE, "
                "checksum TEXT NOT NULL, applied_at TEXT NOT NULL, "
                "app_version TEXT NOT NULL)"
            )
            conexao.execute(
                "INSERT INTO schema_migrations VALUES ('m', 1, 'c', 't', 'v')"
            )
            conexao.commit()
        finally:
            conexao.close()
        assert validate_sqlite_candidate(manager, externo) == 1
        antes = externo.read_bytes()
        with pytest.raises(PersistenceError):
            with manager.open_isolated(externo) as conn:
                conn.execute("INSERT INTO schema_migrations VALUES ('x', 2, 'c', 't', 'v')")
        assert externo.read_bytes() == antes

    def test_arquivo_sqlite_externo_rejeitado_na_conexao_principal(self, tmp_path):
        manager = DatabaseManager(tmp_path / "principal.db")
        externo = tmp_path / "externo.db"
        externo.write_bytes(b"isto nao e sqlite")
        with pytest.raises(PersistenceError):
            with manager.open_isolated(externo) as conn:
                conn.execute("SELECT * FROM sqlite_master").fetchall()

    def test_schema_incompativel_rejeitado(self, tmp_path):
        manager = DatabaseManager(tmp_path / "principal.db")
        externo = tmp_path / "novo.db"
        conexao = sqlite3.connect(externo)
        try:
            conexao.execute(
                "CREATE TABLE schema_migrations ("
                "id TEXT PRIMARY KEY, version INTEGER NOT NULL UNIQUE, "
                "checksum TEXT NOT NULL, applied_at TEXT NOT NULL, "
                "app_version TEXT NOT NULL)"
            )
            conexao.execute(
                "INSERT INTO schema_migrations VALUES ('m', 999, 'c', 't', 'v')"
            )
            conexao.commit()
        finally:
            conexao.close()
        with pytest.raises(PersistenceValidationError):
            validate_sqlite_candidate(manager, externo, max_schema_version=2)

    def test_tabela_obrigatoria_ausente_rejeitada(self, tmp_path):
        manager = DatabaseManager(tmp_path / "principal.db")
        externo = tmp_path / "vazio.db"
        conexao = sqlite3.connect(externo)
        try:
            conexao.execute("CREATE TABLE outra (id INTEGER)")
            conexao.commit()
        finally:
            conexao.close()
        with pytest.raises(PersistenceValidationError):
            validate_sqlite_candidate(manager, externo)
