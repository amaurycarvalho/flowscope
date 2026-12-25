from __future__ import annotations

import json
import logging
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from flowscope.application.persistence_ports import IntegrityReport
from flowscope.infrastructure.action_lock import ActionLock
from flowscope.infrastructure.persistence import diagnostico_operacional
from flowscope.infrastructure.persistence.bootstrap import initialize_persistence
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.integrity_service import (
    IntegrityService,
)
from flowscope.infrastructure.persistence.maintenance_journal import (
    JournalManutencao,
)
from flowscope.infrastructure.persistence.maintenance_service import (
    MaintenanceService,
)


def _gravar_config(paths, bloco: dict) -> None:
    paths.config_path.parent.mkdir(parents=True, exist_ok=True)
    paths.config_path.write_text(
        json.dumps({"persistence": bloco}), encoding="utf-8"
    )


class TestPragmasWal:
    def test_wal_autocheckpoint_e_journal_size_limit_efetivos(self, tmp_path):
        manager = DatabaseManager(
            tmp_path / "wal.db",
            wal_autocheckpoint=123,
            journal_size_limit=8192,
        )
        with manager.connection() as conn:
            assert conn.execute("PRAGMA wal_autocheckpoint").fetchone()[0] == 123
            assert conn.execute("PRAGMA journal_size_limit").fetchone()[0] == 8192
        with manager.connection() as outra:
            assert outra.execute("PRAGMA wal_autocheckpoint").fetchone()[0] == 123
            assert outra.execute("PRAGMA journal_size_limit").fetchone()[0] == 8192


class _FakeChecker:
    def __init__(self, report: IntegrityReport):
        self.report = report
        self.chamadas = 0

    def check(self):
        self.chamadas += 1
        return self.report

    def check_file(self, _path):
        self.chamadas += 1
        return self.report


class TestManutencaoAutomatica:
    def test_executa_optimize_e_checkpoint_e_registra_journal(self, runtime):
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        servico = MaintenanceService(
            runtime.manager,
            runtime.paths,
            runtime.backup,
            now=lambda: agora,
        )
        resultado = servico.manutencao_automatica(escreveu=True)
        assert resultado["sucesso"] is True
        assert resultado["executado"] is True
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("optimize")["status"] == "completed"
        assert journal.ultimo_resultado("checkpoint")["status"] == "completed"

    def test_intervalo_vigente_pula_execucao(self, runtime, caplog):
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        _gravar_config(runtime.paths, {"optimize_interval_hours": 2})
        servico = MaintenanceService(
            runtime.manager,
            runtime.paths,
            runtime.backup,
            now=lambda: agora,
        )
        assert servico.manutencao_automatica()["executado"] is True
        with caplog.at_level(logging.DEBUG, logger="flowscope"):
            segundo = servico.manutencao_automatica()
        assert segundo["executado"] is False
        assert segundo["motivo"] == "intervalo_vigente"
        assert any(
            "intervalo vigente" in rec.message for rec in caplog.records
        )

    def test_leitura_pura_nao_dispara_manutencao(self, runtime, caplog):
        servico = MaintenanceService(
            runtime.manager,
            runtime.paths,
            runtime.backup,
        )
        with caplog.at_level(logging.DEBUG, logger="flowscope"):
            resultado = servico.manutencao_automatica(escreveu=False)
        assert resultado["executado"] is False
        assert resultado["motivo"] == "leitura_pura"
        assert JournalManutencao(runtime.manager).ultimos_resultados() == {}
        assert any("leitura pura" in rec.message for rec in caplog.records)

    def test_falha_registra_log_e_retorna_erro(self, runtime, monkeypatch, caplog):
        servico = MaintenanceService(
            runtime.manager, runtime.paths, runtime.backup
        )
        monkeypatch.setattr(
            servico,
            "_executar_optimize",
            lambda: (_ for _ in ()).throw(PersistenceError("falha")),
        )
        with caplog.at_level(logging.ERROR, logger="flowscope"):
            resultado = servico.manutencao_automatica()
        assert resultado["sucesso"] is False
        assert any(
            "Falha na manutenção automática" in rec.message
            for rec in caplog.records
        )


class TestManutencaoExplicita:
    def test_otimizar_e_checkpoint(self, runtime):
        servico = MaintenanceService(
            runtime.manager, runtime.paths, runtime.backup
        )
        otimizar = servico.otimizar()
        checkpoint = servico.checkpoint()
        assert otimizar["sucesso"] is True
        assert checkpoint["sucesso"] is True
        assert checkpoint["modo"] == "TRUNCATE"
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("optimize") is not None
        assert journal.ultimo_resultado("checkpoint") is not None


class TestVacuum:
    def test_vacuum_explicitado_gera_backup_e_relatorio(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS temp_data (id INTEGER PRIMARY KEY, v TEXT)"
            )
            conn.executemany(
                "INSERT INTO temp_data (v) VALUES (?)",
                [(f"valor-{i}" * 10,) for i in range(100)],
            )
            conn.execute("DELETE FROM temp_data WHERE id % 2 = 0")
        servico = MaintenanceService(
            runtime.manager, runtime.paths, runtime.backup
        )
        resultado = servico.vacuum(confirmado=True)
        assert resultado["sucesso"] is True
        assert resultado["backup_path"]
        assert Path(str(resultado["backup_path"])).exists()
        assert resultado["freelist_depois"] <= resultado["freelist_antes"]
        assert resultado["espaco_recuperado_bytes"] >= 0
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("vacuum")["status"] == "completed"

    def test_vacuum_sem_confirmacao_recusa(self, runtime):
        servico = MaintenanceService(
            runtime.manager, runtime.paths, runtime.backup
        )
        with pytest.raises(PersistenceValidationError):
            servico.vacuum(confirmado=False)

    def test_vacuum_espaco_insuficiente_recusa_sem_backup(self, runtime):
        servico = MaintenanceService(
            runtime.manager,
            runtime.paths,
            runtime.backup,
            disk_usage=lambda _p: SimpleNamespace(free=0),
        )
        existentes = set(runtime.paths.backups_dir.glob("flowscope-*.db"))
        with pytest.raises(PersistenceError):
            servico.vacuum(confirmado=True)
        assert set(runtime.paths.backups_dir.glob("flowscope-*.db")) == existentes
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("vacuum")["status"] == "failed"

    def test_vacuum_respeita_concorrencia_de_escrita(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS dados_v (id INTEGER PRIMARY KEY, v TEXT)"
            )
        servico = MaintenanceService(
            runtime.manager, runtime.paths, runtime.backup
        )
        with runtime.manager.connection() as escritor:
            escritor.execute("BEGIN IMMEDIATE")
            escritor.execute("INSERT INTO dados_v (v) VALUES ('pendente')")
            with pytest.raises(PersistenceError):
                servico.vacuum(confirmado=True)
            escritor.execute("ROLLBACK")

    def test_vacuum_respeita_lock_de_restauracao(self, runtime):
        servico = MaintenanceService(
            runtime.manager,
            runtime.paths,
            runtime.backup,
            espera_lock=0.0,
        )
        lock = ActionLock(
            runtime.manager.db_path.with_name(
                f"{runtime.manager.db_path.name}.restore.lock"
            )
        )
        adquirido = threading.Event()
        liberar = threading.Event()

        def segurar() -> None:
            lock.adquirir(esperar=1)
            adquirido.set()
            liberar.wait(timeout=3)
            lock.liberar()

        thread = threading.Thread(target=segurar)
        thread.start()
        assert adquirido.wait(timeout=2)
        try:
            with pytest.raises(PersistenceError):
                servico.vacuum(confirmado=True)
        finally:
            liberar.set()
            thread.join(timeout=3)


class TestIntegridadePeriodica:
    def test_periodica_devida_executa_e_registra(self, runtime):
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        checker = _FakeChecker(IntegrityReport(ok=True, messages=("ok",)))
        servico = IntegrityService(
            runtime.manager,
            runtime.paths,
            checker=checker,
            now=lambda: agora,
        )
        resultado = servico.verificar_periodico()
        assert resultado["executado"] is True
        assert resultado["sucesso"] is True
        assert checker.chamadas == 1
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("integrity")["details"]["ok"] is True

    def test_verificacao_recente_nao_repete(self, runtime):
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        checker = _FakeChecker(IntegrityReport(ok=True, messages=("ok",)))
        servico = IntegrityService(
            runtime.manager,
            runtime.paths,
            checker=checker,
            now=lambda: agora,
        )
        servico.verificar_periodico()
        segundo = servico.verificar_periodico()
        assert segundo["executado"] is False
        assert segundo["motivo"] == "intervalo_vigente"
        assert checker.chamadas == 1

    def test_falha_detectada_loga_e_aparece_no_diagnostico(
        self, runtime, caplog
    ):
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        checker = _FakeChecker(
            IntegrityReport(ok=False, messages=("corrompido",))
        )
        servico = IntegrityService(
            runtime.manager,
            runtime.paths,
            checker=checker,
            now=lambda: agora,
        )
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            resultado = servico.verificar_periodico()
        assert resultado["sucesso"] is False
        assert any(
            "integridade detectou problemas" in rec.message
            for rec in caplog.records
        )
        relatorio = diagnostico_operacional.DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        assert relatorio["integridade"]["status"] == "failed"
        assert relatorio["integridade"]["details"]["ok"] is False

    def test_verificacao_em_background_usa_thread_propria(self, runtime):
        servico = IntegrityService(runtime.manager, runtime.paths)
        thread = servico.verificar_em_background()
        thread.join(timeout=10)
        assert isinstance(thread, threading.Thread)
        journal = JournalManutencao(runtime.manager)
        assert journal.ultimo_resultado("integrity") is not None

    def test_intervalo_configuravel_por_arquivo(self, paths):
        runtime = initialize_persistence(paths, app_version="test")
        _gravar_config(paths, {"integrity_interval_hours": 1})
        agora = datetime(2026, 1, 1, tzinfo=UTC)
        relogio = [agora]
        checker = _FakeChecker(IntegrityReport(ok=True, messages=("ok",)))
        servico = IntegrityService(
            runtime.manager,
            paths,
            checker=checker,
            now=lambda: relogio[0],
        )
        primeiro = servico.verificar(periodico=True)
        assert primeiro["executado"] is True
        relogio[0] = agora + timedelta(minutes=30)
        recente = servico.verificar(periodico=True)
        assert recente["executado"] is False
        assert recente["motivo"] == "intervalo_vigente"
        relogio[0] = agora + timedelta(hours=2)
        segundo = servico.verificar(periodico=True)
        assert segundo["executado"] is True
        assert checker.chamadas == 2
