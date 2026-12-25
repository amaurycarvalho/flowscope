from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime, timezone

import pytest

from flowscope.application.persistence_ports import IntegrityReport
from flowscope.infrastructure.persistence.backup import BackupService
from flowscope.infrastructure.persistence.errors import (
    PersistenceBackupError,
    PersistenceRestoreError,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker


def _criar_base(manager, nome: str = "t") -> None:
    with manager.write_transaction() as conn:
        conn.execute(f"CREATE TABLE {nome} (id INTEGER PRIMARY KEY, valor TEXT)")


class TestBackup:
    def test_backup_com_aplicacao_em_uso_e_transacao_confirmada(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute("CREATE TABLE dados (id INTEGER PRIMARY KEY, valor TEXT)")
            conn.execute("INSERT INTO dados (valor) VALUES ('a')")
        info = runtime.backup.create_backup(label="uso")
        assert info.path.exists()
        assert info.path.parent == runtime.paths.backups_dir
        assert info.schema_version == runtime.schema_version
        assert info.size_bytes > 0
        assert len(info.sha256) == 64
        with runtime.manager.open_isolated(info.path) as conn:
            assert conn.execute("SELECT valor FROM dados").fetchall() == [("a",)]

    def test_backup_nao_bloqueia_com_conexao_aberta_sem_transacao_explicita(
        self, runtime
    ):
        _criar_base(runtime.manager, "dados")
        with runtime.manager.connection() as ativa:
            ativa.execute("INSERT INTO dados (valor) VALUES ('implicita')")
            info = runtime.backup.create_backup(label="aberta")
        with runtime.manager.open_isolated(info.path) as conn:
            assert conn.execute("SELECT valor FROM dados").fetchall() == [
                ("implicita",)
            ]

    def test_backup_invalido_rejeitado_sem_promocao(self, runtime, monkeypatch):
        monkeypatch.setattr(
            IntegrityChecker,
            "check_file",
            lambda self, path: IntegrityReport(
                ok=False, messages=("corrompido",)
            ),
        )
        existentes = set(runtime.paths.backups_dir.glob("flowscope-*.db"))
        with pytest.raises(PersistenceBackupError):
            runtime.backup.create_backup(label="invalido")
        assert set(runtime.paths.backups_dir.glob("flowscope-*.db")) == existentes
        assert list(runtime.paths.backups_dir.glob(".tmp-*")) == []

    def test_retencao_por_quantidade(self, runtime):
        for arquivo in runtime.paths.backups_dir.glob("*"):
            arquivo.unlink()
        servico = BackupService(
            runtime.manager,
            runtime.paths,
            retention_count=2,
            expected_schema_version=runtime.schema_version,
        )
        infos = []
        for indice in range(3):
            info = servico.create_backup(label=f"b{indice}")
            base = time.time() - (10 - indice) * 60
            os.utime(info.path, (base, base))
            infos.append(info)
        restantes = sorted(
            runtime.paths.backups_dir.glob("flowscope-*.db"),
            key=lambda p: p.name,
        )
        assert infos[0].path not in restantes
        assert len(restantes) == 2
        assert infos[1].path in restantes
        assert infos[2].path in restantes

    def test_retencao_por_idade(self, runtime):
        for arquivo in runtime.paths.backups_dir.glob("*"):
            arquivo.unlink()
        servico = BackupService(
            runtime.manager,
            runtime.paths,
            retention_count=None,
            retention_days=1,
            expected_schema_version=runtime.schema_version,
        )
        antigo = servico.create_backup(label="antigo")
        novo = servico.create_backup(label="novo")
        base = (datetime.now(timezone.utc).timestamp()) - 3 * 86400
        os.utime(antigo.path, (base, base))
        assert servico.prune_backups() == 1
        assert not antigo.path.exists()
        assert novo.path.exists()


class TestRestauracao:
    def test_restauracao_real(self, runtime):
        _criar_base(runtime.manager, "dados")
        with runtime.manager.write_transaction() as conn:
            conn.execute("INSERT INTO dados (valor) VALUES ('original')")
        backup = runtime.backup.create_backup(label="antes")
        with runtime.manager.write_transaction() as conn:
            conn.execute("INSERT INTO dados (valor) VALUES ('depois')")
        runtime.backup.restore_backup(backup.path)
        with runtime.manager.connection() as conn:
            valores = [linha[0] for linha in conn.execute("SELECT valor FROM dados")]
        assert valores == ["original"]

    def test_backup_corrompido_rejeitado_sem_dano(self, runtime):
        _criar_base(runtime.manager, "dados")
        with runtime.manager.write_transaction() as conn:
            conn.execute("INSERT INTO dados (valor) VALUES ('atual')")
        corrompido = runtime.paths.backups_dir / "flowscope-corrompido.db"
        corrompido.write_bytes(b"nao e um banco sqlite")
        with pytest.raises(PersistenceRestoreError):
            runtime.backup.restore_backup(corrompido)
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT valor FROM dados").fetchall() == [("atual",)]

    def test_backup_incompativel_rejeitado(self, runtime):
        _criar_base(runtime.manager, "dados")
        incompativel = runtime.paths.backups_dir / "flowscope-incompativel.db"
        conn = sqlite3.connect(incompativel)
        try:
            conn.execute(
                "CREATE TABLE schema_migrations ("
                "id TEXT PRIMARY KEY, version INTEGER NOT NULL UNIQUE, "
                "checksum TEXT NOT NULL, applied_at TEXT NOT NULL, "
                "app_version TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO schema_migrations VALUES ('futura', 999, 'c', 't', 'v')"
            )
            conn.commit()
        finally:
            conn.close()
        with pytest.raises(PersistenceRestoreError):
            runtime.backup.restore_backup(incompativel)
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM dados").fetchone()[0] == 0

    def test_restauracao_bloqueada_por_escrita_concorrente(self, runtime):
        _criar_base(runtime.manager, "dados")
        backup = runtime.backup.create_backup(label="lock")
        servico = BackupService(
            runtime.manager,
            runtime.paths,
            expected_schema_version=runtime.schema_version,
            restore_wait_seconds=0.1,
            restore_lock_timeout=0.1,
        )
        with runtime.manager.connection() as escritor:
            escritor.execute("BEGIN IMMEDIATE")
            escritor.execute("INSERT INTO dados (valor) VALUES ('pendente')")
            with pytest.raises(PersistenceRestoreError):
                servico.restore_backup(backup.path)
            escritor.execute("ROLLBACK")
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM dados").fetchone()[0] == 0


class TestIntegridade:
    def test_banco_integro(self, runtime):
        relatorio = runtime.integrity.check()
        assert relatorio.ok is True
        assert relatorio.messages == ("ok",)
        assert relatorio.foreign_key_violations == ()

    def test_deteccao_de_corrupcao(self, tmp_path):
        from flowscope.infrastructure.persistence.database import DatabaseManager

        manager = DatabaseManager(tmp_path / "corrompido.db")
        _criar_base(manager, "dados")
        manager.db_path.write_bytes(b"isto esta corrompido")
        relatorio = IntegrityChecker(manager).check()
        assert relatorio.ok is False
        assert relatorio.has_errors is True

    def test_violacao_de_chave_estrangeira_detectada(self, runtime):
        with runtime.manager.connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("CREATE TABLE pai (id INTEGER PRIMARY KEY)")
            conn.execute(
                "CREATE TABLE filho (id INTEGER PRIMARY KEY, "
                "pai_id INTEGER REFERENCES pai(id))"
            )
            conn.execute("INSERT INTO filho (pai_id) VALUES (77)")
        relatorio = runtime.integrity.check()
        assert relatorio.ok is False
        assert relatorio.foreign_key_violations
