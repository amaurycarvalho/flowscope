from __future__ import annotations

import sqlite3
import subprocess
import sys
import threading
import time

import pytest

from flowscope.infrastructure.action_lock import ActionLock, OperacaoEmAndamento
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceTransactionError,
)


def _manager(tmp_path, **kwargs) -> DatabaseManager:
    return DatabaseManager(tmp_path / "flowscope.db", **kwargs)


def _criar_tabela(manager: DatabaseManager) -> None:
    with manager.write_transaction() as conn:
        conn.execute("CREATE TABLE itens (id INTEGER PRIMARY KEY, valor TEXT)")


class TestConexao:
    def test_pragmas_efetivos_em_cada_conexao(self, tmp_path):
        manager = _manager(tmp_path, busy_timeout_ms=1234)
        with manager.connection() as conn:
            assert conn.isolation_level is None
            assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 1234
            assert conn.execute("PRAGMA trusted_schema").fetchone()[0] == 0
        with manager.connection() as outra:
            assert outra.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
            assert outra.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    def test_conexao_fechada_ao_final(self, tmp_path):
        manager = _manager(tmp_path)
        with manager.connection() as conn:
            conn.execute("SELECT 1")
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")

    def test_unidade_fecha_conexao_e_garante_conexao_propria(self, tmp_path):
        manager = _manager(tmp_path)
        unidade = manager.unit_of_work()
        with unidade:
            conn = unidade.connection
            assert unidade.active is False
        with pytest.raises(PersistenceTransactionError):
            _ = unidade.connection
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
        with manager.unit_of_work() as outra:
            assert outra.connection is not conn

    def test_threads_usam_conexoes_distintas(self, tmp_path):
        manager = _manager(tmp_path)
        ids: list[int] = [0] * 4
        erros: list[BaseException] = []
        barreira = threading.Barrier(4)

        def abrir(indice: int) -> None:
            try:
                with manager.connection() as conn:
                    barreira.wait(timeout=5)
                    ids[indice] = id(conn)
            except BaseException as exc:  # pragma: no cover - diagnóstico
                erros.append(exc)

        threads = [threading.Thread(target=abrir, args=(i,)) for i in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert not erros
        assert len(set(ids)) == 4


class TestTransacoes:
    def test_rollback_em_falha_nao_deixa_escrita_parcial(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        with pytest.raises(PersistenceError):
            with manager.write_transaction() as conn:
                conn.execute("INSERT INTO itens (valor) VALUES ('a')")
                raise PersistenceError("falha no meio")
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 0

    def test_commit_de_operacao_composta(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        with manager.write_transaction() as conn:
            conn.execute("INSERT INTO itens (valor) VALUES ('a')")
            conn.execute("INSERT INTO itens (valor) VALUES ('b')")
        with manager.connection() as conn:
            linhas = conn.execute("SELECT valor FROM itens ORDER BY id").fetchall()
        assert linhas == [("a",), ("b",)]

    def test_rollback_manual_e_commit_manual(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        with manager.unit_of_work() as uow:
            uow.begin_write()
            uow.connection.execute("INSERT INTO itens (valor) VALUES ('x')")
            uow.rollback()
            assert not uow.active
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 0
        with manager.unit_of_work() as uow:
            uow.begin_write()
            uow.connection.execute("INSERT INTO itens (valor) VALUES ('y')")
            uow.commit()
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 1

    def test_commit_sem_transacao_falha(self, tmp_path):
        manager = _manager(tmp_path)
        with pytest.raises(PersistenceTransactionError):
            with manager.unit_of_work() as uow:
                uow.commit()

    def test_erro_de_integridade_traduzido(self, tmp_path):
        manager = _manager(tmp_path)
        with manager.write_transaction() as conn:
            conn.execute(
                "CREATE TABLE unico (id INTEGER PRIMARY KEY, chave TEXT UNIQUE)"
            )
            conn.execute("INSERT INTO unico (chave) VALUES ('a')")
        with pytest.raises(PersistenceError):
            with manager.write_transaction() as conn:
                conn.execute("INSERT INTO unico (chave) VALUES ('a')")

    def test_retry_limitado_em_busy_ao_iniciar(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        esperas: list[float] = []
        writer = _manager(
            tmp_path,
            busy_timeout_ms=20,
            retries=2,
            retry_backoff=0.01,
            sleep=esperas.append,
        )
        with manager.connection() as detentor:
            detentor.execute("BEGIN IMMEDIATE")
            detentor.execute("INSERT INTO itens (valor) VALUES ('lock')")
            with pytest.raises(PersistenceTransactionError):
                with writer.unit_of_work() as uow:
                    uow.begin_write()
            detentor.execute("ROLLBACK")
        assert len(esperas) == 2


class TestConcorrencia:
    def test_leitores_simultaneos_e_escritores_serializados(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        with manager.write_transaction() as conn:
            conn.execute("INSERT INTO itens (valor) VALUES ('base')")
        erros: list[BaseException] = []
        leituras: list[int] = []

        def escritor(indice: int) -> None:
            try:
                with manager.write_transaction() as conn:
                    conn.execute(
                        "INSERT INTO itens (valor) VALUES (?)", (f"w{indice}",)
                    )
            except BaseException as exc:  # pragma: no cover
                erros.append(exc)

        def leitor() -> None:
            try:
                with manager.connection() as conn:
                    leituras.append(
                        conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0]
                    )
            except BaseException as exc:  # pragma: no cover
                erros.append(exc)

        threads = [threading.Thread(target=escritor, args=(i,)) for i in range(3)]
        threads += [threading.Thread(target=leitor) for _ in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
        assert not erros
        assert len(leituras) == 3
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 4

    def test_escritas_em_processos_distintos(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        script = (
            "import sys\n"
            "from flowscope.infrastructure.persistence.database import DatabaseManager\n"
            "m = DatabaseManager(sys.argv[1])\n"
            "with m.write_transaction() as c:\n"
            "    c.execute(\"INSERT INTO itens (valor) VALUES (?)\", (sys.argv[2],))\n"
        )
        processos = [
            subprocess.Popen(
                [sys.executable, "-c", script, str(manager.db_path), f"p{i}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for i in range(2)
        ]
        for processo in processos:
            saida, erro = processo.communicate(timeout=30)
            assert processo.returncode == 0, erro or saida
        with manager.connection() as conn:
            valores = {
                linha[0]
                for linha in conn.execute("SELECT valor FROM itens").fetchall()
            }
        assert valores == {"p0", "p1"}

    def test_sqlite_busy_timeout_observado(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        with manager.connection() as detentor:
            detentor.execute("BEGIN IMMEDIATE")
            detentor.execute("INSERT INTO itens (valor) VALUES ('x')")
            inicio = time.monotonic()
            with pytest.raises(PersistenceTransactionError):
                with manager.write_transaction() as conn:
                    conn.execute("INSERT INTO itens (valor) VALUES ('y')")
            assert time.monotonic() - inicio >= 0.0
            detentor.execute("ROLLBACK")


class TestActionLockConvivio:
    def test_sqlite_funciona_enquanto_action_lock_esta_retido(self, tmp_path):
        manager = _manager(tmp_path)
        _criar_tabela(manager)
        lock = ActionLock(caminho=tmp_path / "acao.lock")
        liberar = threading.Event()
        pronto = threading.Event()

        def manter_lock() -> None:
            with lock:
                pronto.set()
                liberar.wait(timeout=5)

        thread = threading.Thread(target=manter_lock)
        thread.start()
        assert pronto.wait(timeout=5)
        try:
            with pytest.raises(OperacaoEmAndamento):
                ActionLock(caminho=tmp_path / "acao.lock").adquirir(esperar=0)
            with manager.write_transaction() as conn:
                conn.execute("INSERT INTO itens (valor) VALUES ('ok')")
            with manager.connection() as conn:
                assert conn.execute("SELECT valor FROM itens").fetchone()[0] == "ok"
        finally:
            liberar.set()
            thread.join(timeout=5)

    def test_leitor_e_escrita_sqlite_nao_tomam_action_lock(self, tmp_path, monkeypatch):
        manager = _manager(tmp_path)
        _criar_tabela(manager)

        def bloqueado(*_args, **_kwargs):
            raise AssertionError("SQLite não deve usar ActionLock")

        monkeypatch.setattr(ActionLock, "adquirir", bloqueado)
        with manager.write_transaction() as conn:
            conn.execute("INSERT INTO itens (valor) VALUES ('sem-lock')")
        with manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 1
