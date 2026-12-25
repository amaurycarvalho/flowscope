from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from flowscope.infrastructure.persistence.bootstrap import initialize_persistence
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.diagnostics import (
    PersistenceDiagnostics,
)
from flowscope.infrastructure.persistence.diagnostico_operacional import (
    DiagnosticoOperacional,
)
from flowscope.infrastructure.persistence.housekeeping_config import (
    INTERVALO_INTEGRIDADE_HORAS_PADRAO,
    INTERVALO_OPTIMIZE_HORAS_PADRAO,
    JOURNAL_SIZE_LIMIT_BYTES_PADRAO,
    RETENCAO_BACKUP_QUANTIDADE_PADRAO,
    RETENCAO_OPERACIONAL_DIAS_PADRAO,
    TTL_PADRAO_DIAS,
    WAL_AUTOCHECKPOINT_PAGINAS_PADRAO,
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.maintenance_journal import (
    JournalManutencao,
)
from flowscope.infrastructure.persistence import (
    diagnostico_operacional as diag_module,
)


def _gravar_config(paths, bloco: dict) -> None:
    paths.config_path.parent.mkdir(parents=True, exist_ok=True)
    paths.config_path.write_text(
        json.dumps({"persistence": bloco}), encoding="utf-8"
    )


class TestConfiguracaoPersistencia:
    def test_ausente_usa_padroes_seguros(self, paths):
        cfg = ler_configuracao_persistence(paths)
        assert cfg.raw_ttl_days == TTL_PADRAO_DIAS
        assert cfg.backup_retention_count == RETENCAO_BACKUP_QUANTIDADE_PADRAO
        assert cfg.backup_retention_days is None
        assert (
            cfg.operational_retention_days == RETENCAO_OPERACIONAL_DIAS_PADRAO
        )
        assert (
            cfg.integrity_interval_hours == INTERVALO_INTEGRIDADE_HORAS_PADRAO
        )
        assert cfg.optimize_interval_hours == INTERVALO_OPTIMIZE_HORAS_PADRAO
        assert cfg.wal_autocheckpoint == WAL_AUTOCHECKPOINT_PAGINAS_PADRAO
        assert cfg.journal_size_limit == JOURNAL_SIZE_LIMIT_BYTES_PADRAO

    def test_valores_validos_sao_lidos(self, paths):
        _gravar_config(
            paths,
            {
                "raw_ttl_days": 12,
                "housekeeping_interval_hours": 6,
                "backup_retention_count": 4,
                "backup_retention_days": 20,
                "operational_retention_days": 15,
                "integrity_interval_hours": 48,
                "optimize_interval_hours": 3,
                "wal_autocheckpoint": 250,
                "journal_size_limit": 8192,
            },
        )
        cfg = ler_configuracao_persistence(paths)
        assert cfg.raw_ttl_days == 12
        assert cfg.housekeeping_interval_hours == 6
        assert cfg.backup_retention_count == 4
        assert cfg.backup_retention_days == 20
        assert cfg.operational_retention_days == 15
        assert cfg.integrity_interval_hours == 48
        assert cfg.optimize_interval_hours == 3
        assert cfg.wal_autocheckpoint == 250
        assert cfg.journal_size_limit == 8192

    def test_invalidos_rejeitam_bool_e_aplicam_minimos(self, paths):
        _gravar_config(
            paths,
            {
                "raw_ttl_days": True,
                "housekeeping_interval_hours": "24",
                "backup_retention_count": False,
                "backup_retention_days": True,
                "operational_retention_days": 0,
                "integrity_interval_hours": -5,
                "optimize_interval_hours": 0,
                "wal_autocheckpoint": 0,
                "journal_size_limit": 1,
            },
        )
        cfg = ler_configuracao_persistence(paths)
        assert cfg.raw_ttl_days == TTL_PADRAO_DIAS
        assert cfg.housekeeping_interval_hours == 24
        assert cfg.backup_retention_count == RETENCAO_BACKUP_QUANTIDADE_PADRAO
        assert cfg.backup_retention_days is None
        assert cfg.operational_retention_days == 1
        assert cfg.integrity_interval_hours == 1
        assert cfg.optimize_interval_hours == 1
        assert cfg.wal_autocheckpoint == 1
        assert cfg.journal_size_limit == 4096


class TestBootstrapRetencao:
    def test_retencao_de_backup_configurada_e_aplicada(self, paths):
        _gravar_config(paths, {"backup_retention_count": 1})
        runtime = initialize_persistence(paths, app_version="test")
        primeiro = runtime.backup.create_backup(label="primeiro")
        segundo = runtime.backup.create_backup(label="segundo")
        arquivos = set(paths.backups_dir.glob("flowscope-*.db"))
        assert len(arquivos) == 1
        assert segundo.path in arquivos
        assert primeiro.path not in arquivos


class TestSnapshotRuntime:
    def test_snapshot_inclui_versoes_e_parametros_efetivos(self, paths):
        _gravar_config(
            paths,
            {"wal_autocheckpoint": 321, "journal_size_limit": 8192},
        )
        runtime = initialize_persistence(paths, app_version="9.9.9")
        snapshot = PersistenceDiagnostics(
            runtime.manager, app_version="9.9.9"
        ).snapshot()
        assert snapshot.schema_version == 18
        assert snapshot.app_version == "9.9.9"
        assert snapshot.page_size > 0
        assert snapshot.journal_mode == "wal"
        assert snapshot.wal_autocheckpoint == 321
        assert snapshot.journal_size_limit == 8192


class TestRelatorioOperacional:
    def test_relatorio_completo_e_banco_sem_backups(self, runtime):
        for arquivo in runtime.paths.backups_dir.glob("*"):
            arquivo.unlink()
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        assert relatorio["sucesso"] is True
        assert relatorio["backup"]["quantidade"] == 0
        assert relatorio["backup"]["ultimo"] is None
        assert relatorio["runtime"]["schema_version"] == 18
        assert "disponivel" in relatorio["estatisticas_tabelas"]
        assert relatorio["referencias_ausentes"]["referencias_ausentes"]["total"] == 0

    def test_relatorio_com_backup_dominio_e_integridade(self, runtime):
        for arquivo in runtime.paths.backups_dir.glob("*"):
            arquivo.unlink()
        info = runtime.backup.create_backup(label="diag")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO cutover_state "
                "(domain, legacy_source, active_source, "
                "equivalence_validated, updated_at) "
                "VALUES ('mercado', 'legado', 'sqlite', 1, '2026-01-01')"
            )
        journal = JournalManutencao(runtime.manager)
        agora = datetime.now(UTC)
        journal.registrar(
            "integrity",
            status="completed",
            started_at=agora,
            finished_at=agora,
            details={"ok": True, "messages": ["ok"]},
        )
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        assert relatorio["backup"]["quantidade"] == 1
        assert relatorio["backup"]["ultimo"]["path"] == str(info.path)
        assert relatorio["dominios"][0]["domain"] == "mercado"
        assert relatorio["dominios"][0]["active_source"] == "sqlite"
        assert relatorio["integridade"]["details"]["ok"] is True
        assert relatorio["arquivos"]["banco_bytes"] > 0


class TestReferenciasAusentes:
    def _inserir_documento(self, runtime, chave: str) -> None:
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO documento "
                "(escopo, chave_estavel, tipo, criado_em, atualizado_em) "
                "VALUES ('documentos:XPML11', ?, 'documento', 't', 't')",
                (chave,),
            )

    def test_classifica_ausente_url_invalido_backup_e_payload(self, runtime):
        self._inserir_documento(runtime, "documentos/ausente.pdf")
        self._inserir_documento(runtime, "https://example.com/a.pdf")
        self._inserir_documento(runtime, "/caminho/absoluto.pdf")
        self._inserir_documento(runtime, "../fora.pdf")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO cutover_state "
                "(domain, legacy_source, active_source, backup_path, updated_at) "
                "VALUES ('mercado', 'legado', 'sqlite', "
                "'/tmp/backup-inexistente.db', 't')"
            )
            conn.execute(
                "INSERT INTO cache_estado "
                "(chave, dominio, dataset, cached_at, payload_relativo, "
                "atualizado_em) VALUES "
                "('k1', 'mercado', 'portfolio', 't', "
                "'cache_estado_payloads/ausente.json', 't')"
            )
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        aus = relatorio["referencias_ausentes"]
        assert aus["referencias_ausentes"]["total"] >= 1
        assert any(
            item["valor"] == "documentos/ausente.pdf"
            for item in aus["referencias_ausentes"]["amostra"]
        )
        assert aus["urls_ignoradas"]["total"] >= 1
        assert aus["caminhos_invalidos"]["total"] >= 2
        assert aus["backups_cutover_ausentes"]["total"] == 1
        assert aus["payloads_ausentes"]["total"] == 1


class TestDbstat:
    def test_dbstat_disponivel_reporta_tabelas(self, runtime):
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        estatisticas = relatorio["estatisticas_tabelas"]
        if estatisticas["disponivel"]:
            assert estatisticas["tabelas"]
            assert any(
                item["tabela"] == "schema_migrations"
                for item in estatisticas["tabelas"]
            )

    def test_dbstat_ausente_nao_falha(self, runtime, monkeypatch):
        monkeypatch.setattr(
            diag_module,
            "detect_compiled_capabilities",
            lambda _conn: {"dbstat": False},
        )
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        estatisticas = relatorio["estatisticas_tabelas"]
        assert estatisticas["disponivel"] is False
        assert estatisticas["motivo"] == "capacidade_ausente"
        assert estatisticas["tabelas"] == []
        assert relatorio["sucesso"] is True


class TestDiagnosticoReadOnly:
    def test_nao_executa_integrity_check_nem_escreve(self, runtime, monkeypatch):
        def falha(*_args, **_kwargs):
            raise AssertionError("integrity_check não deve ser executado")

        from flowscope.infrastructure.persistence.integrity import (
            IntegrityChecker,
        )

        monkeypatch.setattr(IntegrityChecker, "check", falha)
        monkeypatch.setattr(IntegrityChecker, "check_file", falha)

        sentencas: list[str] = []
        original = DatabaseManager._open_main

        def abrir_com_trace(self):
            conn = original(self)
            conn.set_trace_callback(sentencas.append)
            return conn

        monkeypatch.setattr(DatabaseManager, "_open_main", abrir_com_trace)
        relatorio = DiagnosticoOperacional(
            runtime.manager, runtime.paths, runtime.diagnostics
        ).relatorio()
        assert relatorio["sucesso"] is True
        proibidas = (
            "INSERT",
            "UPDATE",
            "DELETE",
            "REPLACE",
            "CREATE",
            "DROP",
            "ALTER",
            "VACUUM",
            "REINDEX",
            "ATTACH",
        )
        assert not any(
            sql.strip().upper().startswith(proibidas)
            for sql in sentencas
        )
        assert not any(
            "integrity_check" in sql.lower() for sql in sentencas
        )


def test_journal_ultima_execucao_ignora_status_quando_nao_filtrado(
    runtime,
):
    journal = JournalManutencao(runtime.manager)
    antigo = datetime.now(UTC) - timedelta(hours=2)
    journal.registrar(
        "optimize",
        status="completed",
        started_at=antigo,
        finished_at=antigo,
    )
    assert journal.ultima_execucao("optimize") == antigo
