from __future__ import annotations

import json
import threading
from datetime import date
from pathlib import Path

import pytest

from flowscope.application.migracao_automatica import (
    EventoProgressoMigracao,
    OrquestradorMigracaoAutomatica,
)
from flowscope.application.migrar_calendario import MigrarCalendarioUseCase
from flowscope.application.migrar_dominio import ResultadoValidacao
from flowscope.domain.persistence import DOMINIO_CALENDARIO
from flowscope.infrastructure.action_lock import ActionLock
from flowscope.infrastructure.persistence.backup import BackupService
from flowscope.infrastructure.persistence.calendar_migration import (
    CalendarMigrationService,
)
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.cutover import (
    CutoverService,
    EquivalenceCheck,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceBackupError,
    PersistenceCutoverError,
)


class _GatewayFake:
    def __init__(
        self,
        *,
        source: str = "legacy",
        importacoes: tuple[dict[str, object], ...] | None = None,
        validacao: bool = True,
        falha_importacao: bool = False,
        falha_validacao: bool = False,
        falha_cutover: bool = False,
    ) -> None:
        self.source = source
        self.importacoes = (
            importacoes
            if importacoes is not None
            else ({"records_read": 1, "records_inserted": 1},)
        )
        self.validacao = validacao
        self.falha_importacao = falha_importacao
        self.falha_validacao = falha_validacao
        self.falha_cutover = falha_cutover
        self.import_calls = 0
        self.valid_calls = 0
        self.cutover_calls = 0
        self.evento_inicio: threading.Event | None = None
        self.evento_liberar: threading.Event | None = None

    def active_source(self) -> str:
        return self.source

    def importar_legado(self):
        self.import_calls += 1
        if self.evento_inicio is not None:
            self.evento_inicio.set()
        if self.evento_liberar is not None:
            self.evento_liberar.wait(timeout=3)
        if self.falha_importacao:
            raise RuntimeError("falha simulada de importação")
        return self.importacoes

    def validar_equivalencia(self):
        self.valid_calls += 1
        if self.falha_validacao:
            raise RuntimeError("falha simulada de validação")
        return ResultadoValidacao(passed=self.validacao)

    def executar_cutover(self):
        self.cutover_calls += 1
        if self.falha_cutover:
            raise PersistenceCutoverError("falha simulada de cutover")
        self.source = "sqlite"
        return {"active_source": "sqlite", "backup_path": "/tmp/backup.db"}


class TestOrquestradorMigracaoAutomatica:
    def test_ordem_de_dependencia_mercado_primeiro(self):
        chamadas: list[str] = []

        class _Reg(_GatewayFake):
            def __init__(self, nome):
                super().__init__()
                self.nome = nome

            def importar_legado(self):
                chamadas.append(self.nome)
                return super().importar_legado()

        orquestrador = OrquestradorMigracaoAutomatica(
            {
                "calendario": _Reg("calendario"),
                "performance": _Reg("performance"),
                "mercado": _Reg("mercado"),
            }
        )
        relatorio = orquestrador.executar()
        assert relatorio.sucesso
        assert chamadas == ["mercado", "performance", "calendario"]
        assert [r.dominio for r in relatorio.resultados] == [
            "mercado",
            "performance",
            "calendario",
        ]

    def test_dominio_ja_em_sqlite_e_ignorado(self):
        gateway = _GatewayFake(source="sqlite")
        relatorio = OrquestradorMigracaoAutomatica(
            {"mercado": gateway}
        ).executar()
        assert relatorio.resultados[0].status == "sqlite_ja_ativo"
        assert relatorio.resultados[0].reexecucao is True
        assert gateway.import_calls == 0
        assert gateway.valid_calls == 0
        assert gateway.cutover_calls == 0

    def test_sem_legado_elegivel_nao_migra(self):
        gateway = _GatewayFake(importacoes=())
        relatorio = OrquestradorMigracaoAutomatica(
            {"calendario": gateway}
        ).executar()
        assert relatorio.resultados[0].status == "sem_legado"
        assert gateway.valid_calls == 0
        assert gateway.cutover_calls == 0

    def test_falha_em_um_dominio_nao_bloqueia_os_demais(self):
        falha = _GatewayFake(falha_importacao=True)
        ok = _GatewayFake()
        relatorio = OrquestradorMigracaoAutomatica(
            {"mercado": falha, "performance": ok}
        ).executar()
        assert not relatorio.sucesso
        assert relatorio.resultados[0].status == "falha"
        assert relatorio.resultados[1].status == "migrado"
        assert falha.source == "legacy"
        assert ok.source == "sqlite"

    def test_retry_na_execucao_seguinte(self):
        gateway = _GatewayFake(falha_importacao=True)
        orquestrador = OrquestradorMigracaoAutomatica(
            {"mercado": gateway}
        )
        primeiro = orquestrador.executar()
        assert primeiro.resultados[0].status == "falha"
        assert gateway.source == "legacy"
        gateway.falha_importacao = False
        segundo = orquestrador.executar()
        assert segundo.resultados[0].status == "migrado"
        assert gateway.source == "sqlite"
        assert gateway.cutover_calls == 1

    def test_falha_de_validacao_mantem_legado_e_repete(self):
        gateway = _GatewayFake(validacao=False)
        orquestrador = OrquestradorMigracaoAutomatica(
            {"calendario": gateway}
        )
        primeiro = orquestrador.executar()
        assert primeiro.resultados[0].status == "falha"
        assert gateway.source == "legacy"
        gateway.validacao = True
        segundo = orquestrador.executar()
        assert segundo.resultados[0].status == "migrado"
        assert gateway.source == "sqlite"

    def test_duas_instancias_concorrentes_sob_lock(self):
        gateway = _GatewayFake()
        gateway.evento_inicio = threading.Event()
        gateway.evento_liberar = threading.Event()
        lock_path = Path("/tmp") / f"flowscope-test-{id(gateway)}.lock"
        orq1 = OrquestradorMigracaoAutomatica(
            {"mercado": gateway},
            lock=ActionLock(lock_path),
            espera_lock=0.0,
        )
        orq2 = OrquestradorMigracaoAutomatica(
            {"mercado": gateway},
            lock=ActionLock(lock_path),
            espera_lock=0.0,
        )
        resultado1: list = []
        thread = threading.Thread(target=lambda: resultado1.append(orq1.executar()))
        thread.start()
        assert gateway.evento_inicio.wait(timeout=2)
        relatorio2 = orq2.executar()
        gateway.evento_liberar.set()
        thread.join(timeout=3)
        assert relatorio2.bloqueado is True
        assert resultado1[0].resultados[0].status == "migrado"
        assert gateway.cutover_calls == 1

    def test_presenca_legada_reconhece_qualitativas_e_ausencia(
        self, tmp_path
    ):
        from flowscope.infrastructure.persistence.legacy_presence import (
            dominio_tem_legado,
        )
        from flowscope.infrastructure.persistence.paths import DataPaths

        paths = DataPaths.for_injected_cache(tmp_path)
        assert not dominio_tem_legado(
            "avaliacoes_qualitativas", paths
        )
        pasta = tmp_path / "fundamental-qualitative"
        pasta.mkdir()
        (pasta / "PETR4.json").write_text(
            json.dumps({"avaliacoes": {}}), encoding="utf-8"
        )
        assert dominio_tem_legado("avaliacoes_qualitativas", paths)

    def test_progresso_publica_etapas_e_conclusao(self):
        gateway = _GatewayFake()
        eventos: list[EventoProgressoMigracao] = []
        relatorio = OrquestradorMigracaoAutomatica(
            {"mercado": gateway}
        ).executar(ao_progresso=eventos.append)
        assert relatorio.sucesso
        assert [evento.etapa for evento in eventos] == [
            "importacao",
            "importacao",
            "validacao",
            "validacao",
            "cutover",
            "cutover",
            "concluido",
        ]
        assert eventos[0].atual == 0
        assert eventos[1].atual == 1
        assert eventos[3].atual == 2
        assert eventos[5].atual == 3
        assert all(evento.total == 3 for evento in eventos)
        assert "Mercado: importando dados legados..." == eventos[0].mensagem
        assert "1 lidos, 1 inseridos" in eventos[1].mensagem
        assert "Mercado: equivalência aprovada." == eventos[3].mensagem
        assert "Backup: backup.db" in eventos[5].mensagem
        assert eventos[-1].nivel == "success"
        assert "concluída" in eventos[-1].mensagem

    def test_progresso_registra_falha_de_validacao_e_legado_preservado(self):
        validacao = ResultadoValidacao(
            passed=False,
            checks=(
                {
                    "name": "contagem",
                    "passed": False,
                    "details": "legado=1 banco=0",
                },
            ),
        )

        class _GatewayValidacao(_GatewayFake):
            def validar_equivalencia(self):
                return validacao

        gateway = _GatewayValidacao()
        eventos: list[EventoProgressoMigracao] = []
        relatorio = OrquestradorMigracaoAutomatica(
            {"mercado": gateway}
        ).executar(ao_progresso=eventos.append)
        assert relatorio.resultados[0].status == "falha"
        erro = next(
            evento for evento in eventos if evento.nivel == "error"
        )
        assert "validação de equivalência reprovada" in erro.mensagem
        assert "contagem (legado=1 banco=0)" in erro.mensagem
        assert erro.atual == 3
        assert "Mercado" in eventos[-1].mensagem
        assert "permanecem em legado" in eventos[-1].mensagem

    def test_progresso_registra_bloqueio_por_lock(self):
        class _LockBloqueado:
            def adquirir(self, esperar=0.0):
                del esperar
                raise RuntimeError("lock ocupado")

            def liberar(self):
                return None

        gateway = _GatewayFake()
        eventos: list[EventoProgressoMigracao] = []
        relatorio = OrquestradorMigracaoAutomatica(
            {"mercado": gateway},
            lock=_LockBloqueado(),
            espera_lock=0.0,
        ).executar(ao_progresso=eventos.append)
        assert relatorio.bloqueado is True
        assert eventos[0].etapa == "bloqueado"
        assert eventos[0].nivel == "warning"
        assert "bloqueada" in eventos[0].mensagem

    def test_dominios_pendentes_excluem_gateway_sem_legado(self):
        class _GatewaySemLegado(_GatewayFake):
            def possui_legado(self):
                return False

        gateway = _GatewaySemLegado()
        eventos: list[EventoProgressoMigracao] = []
        orquestrador = OrquestradorMigracaoAutomatica(
            {"avaliacoes_qualitativas": gateway}
        )
        assert orquestrador.dominios_pendentes() == ()
        relatorio = orquestrador.executar(ao_progresso=eventos.append)
        assert relatorio.resultados[0].status == "sem_legado"
        assert gateway.import_calls == 0
        assert gateway.valid_calls == 0
        assert gateway.cutover_calls == 0
        assert not any(
            "importando dados legados" in evento.mensagem
            for evento in eventos
        )

    def test_dominios_pendentes_respeita_ordem_e_estado(self):
        orquestrador = OrquestradorMigracaoAutomatica(
            {
                "calendario": _GatewayFake(),
                "mercado": _GatewayFake(source="sqlite"),
                "performance": _GatewayFake(),
            }
        )
        assert orquestrador.dominios_pendentes() == (
            "performance",
            "calendario",
        )

    def test_importacao_so_com_inconsistencias_nao_ativa_sqlite(self):
        gateway = _GatewayFake(
            importacoes=(
                {"records_read": 1, "records_inconsistent": 1},
            )
        )
        relatorio = OrquestradorMigracaoAutomatica(
            {"calendario": gateway}
        ).executar()
        assert relatorio.resultados[0].status == "falha"
        assert gateway.source == "legacy"
        assert gateway.cutover_calls == 0


class _BackupFalha:
    def create_backup(self, *, label=None):
        raise PersistenceBackupError("falha simulada de backup")

    def restore_backup(self, path):
        raise PersistenceBackupError("falha simulada de restauração")


class TestBackupAutomaticoERestauracao:
    def test_falha_de_backup_bloqueia_cutover(self, runtime):
        cutover = CutoverService(
            runtime.manager, runtime.paths, _BackupFalha()
        )
        cutover.validate_domain(
            "dominio_teste", [EquivalenceCheck("ok", True)]
        )
        with pytest.raises(PersistenceCutoverError):
            cutover.cutover("dominio_teste")
        assert cutover.active_source("dominio_teste") == "legacy"

    def test_retencao_aplicada_nos_backups_de_cutover(self, runtime):
        backups = BackupService(
            runtime.manager,
            runtime.paths,
            retention_count=1,
            expected_schema_version=runtime.schema_version,
        )
        cutover = CutoverService(runtime.manager, runtime.paths, backups)
        cutover.validate_domain(
            "dominio_teste", [EquivalenceCheck("ok", True)]
        )
        cutover.cutover("dominio_teste")
        cutover.cutover("dominio_teste")
        arquivos = list(runtime.paths.backups_dir.glob("flowscope-*.db"))
        assert len(arquivos) == 1

    def test_restauracao_explicita_mantem_sqlite_ativo(self, runtime, paths):
        legacy_ano = {
            "schema_version": 2,
            "year": 2026,
            "source": "ANBIMA",
            "source_url": "https://example.test",
            "fetched_at": "2026-01-01T00:00:00+00:00",
            "ttl_seconds": 3600,
            "published": True,
            "holidays": [
                {
                    "date": "2026-01-01",
                    "weekday": 3,
                    "name": "Confraternização",
                    "source": "ANBIMA",
                }
            ],
        }
        destino = paths.legacy_root / "calendar" / "holidays" / "2026.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(legacy_ano), encoding="utf-8")
        servico = CalendarMigrationService(
            runtime.manager, paths, runtime.backup
        )
        servico.importar_legado()
        servico.validar_equivalencia()
        cutover_res = servico.executar_cutover()
        backup = Path(str(cutover_res["backup_path"]))
        repo = CalendarSQLiteRepository(runtime.manager, paths)
        assert repo.read(2026) is not None
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO calendario_ano "
                "(year, schema_version, source, atualizado_em) "
                "VALUES (2025, 2, 'ANBIMA', '2026-01-01T00:00:00+00:00')"
            )
        cutover = CutoverService(runtime.manager, paths, runtime.backup)
        cutover.restaurar_backup(DOMINIO_CALENDARIO, backup)
        assert cutover.active_source(DOMINIO_CALENDARIO) == "sqlite"
        assert repo.read(2026) is not None
        assert repo.read(2025) is None

    def test_validacao_em_sqlite_nao_volta_para_legado(self, runtime):
        cutover = CutoverService(
            runtime.manager, runtime.paths, runtime.backup
        )
        cutover.validate_domain(
            "dominio_teste", [EquivalenceCheck("ok", True)]
        )
        cutover.cutover("dominio_teste")
        cutover.validate_domain(
            "dominio_teste", [EquivalenceCheck("falha", False)]
        )
        assert cutover.active_source("dominio_teste") == "sqlite"


class TestAutomacaoIntegradaComCalendario:
    def test_automacao_reporta_estado_sem_duplicar_no_comando_manual(
        self, runtime, paths
    ):
        legacy_ano = {
            "schema_version": 2,
            "year": 2026,
            "source": "ANBIMA",
            "source_url": "https://example.test",
            "fetched_at": "2026-01-01T00:00:00+00:00",
            "ttl_seconds": 3600,
            "published": True,
            "holidays": [
                {
                    "date": "2026-01-01",
                    "weekday": 3,
                    "name": "Confraternização",
                    "source": "ANBIMA",
                }
            ],
        }
        destino = paths.legacy_root / "calendar" / "holidays" / "2026.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(legacy_ano), encoding="utf-8")
        servico = CalendarMigrationService(
            runtime.manager, paths, runtime.backup
        )
        relatorio = OrquestradorMigracaoAutomatica(
            {"calendario": servico}
        ).executar()
        assert relatorio.resultados[0].status == "migrado"
        manual = MigrarCalendarioUseCase(servico).executar()
        assert manual.sucesso is True
        assert manual.reexecucao is True
        assert manual.estado == "sqlite"
        repo = CalendarSQLiteRepository(runtime.manager, paths)
        assert repo.anos_persistidos() == [2026]
        assert destino.exists()

    def test_arquivo_corrompido_mantem_legado_e_arquivos(self, runtime, paths):
        destino = paths.legacy_root / "calendar" / "holidays" / "2026.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("nao-json", encoding="utf-8")
        servico = CalendarMigrationService(
            runtime.manager, paths, runtime.backup
        )
        relatorio = OrquestradorMigracaoAutomatica(
            {"calendario": servico}
        ).executar()
        assert relatorio.resultados[0].status == "falha"
        assert servico.active_source() == "legacy"
        assert destino.exists()
        repo = CalendarSQLiteRepository(runtime.manager, paths)
        assert repo.anos_persistidos() == []
