from __future__ import annotations

import argparse
import json
import os
import threading
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from flowscope.application.performance.modelos import (
    PerformanceBenchmark,
    PerformanceCacheKey,
    PerformanceTicker,
    benchmark_para_dict,
)
from flowscope.application.performance.snapshot import montar_snapshot
from flowscope.infrastructure.action_lock import ActionLock, caminho_lock_global
from flowscope.infrastructure.performance import (
    JsonPerformanceCache,
    JsonPerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.housekeeping_service import (
    HousekeepingService,
    TTL_MINIMO_DIAS,
    ler_config_persistence,
)
from flowscope.infrastructure.persistence.performance_migration import (
    PerformanceMigrationService,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)
from flowscope.presentation import cli_persistencia
from flowscope.presentation.cli import build_parser


def _snapshot(valor: float = 1.5) -> dict:
    payload = {
        "benchmarks": ["IFIX"],
        "default": "IFIX",
        "ticker_types": {"XPML11": "FII"},
        "results": {
            "IFIX": benchmark_para_dict(
                PerformanceBenchmark(
                    benchmark="IFIX",
                    tickers=(
                        PerformanceTicker("XPML11", valor, 1.0, valor - 1.0, 10),
                    ),
                    return_basis="total",
                )
            )
        },
    }
    return montar_snapshot(
        payload,
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        source="gui",
        cached_at=datetime(2026, 1, 2, tzinfo=UTC),
    )


def _chave(tickers=("XPML11",)) -> PerformanceCacheKey:
    return PerformanceCacheKey(
        schema_version=1,
        index="IFIX",
        ref_date=date(2026, 1, 1),
        period_days=30,
        sampling_method="amostra",
        tickers=tickers,
        return_basis="total",
    )


def _resultado(valor: float = 1.5) -> dict:
    return benchmark_para_dict(
        PerformanceBenchmark(
            benchmark="IFIX",
            tickers=(
                PerformanceTicker("XPML11", valor, 1.0, valor - 1.0, 10),
            ),
            return_basis="total",
        )
    )


def _preparar_performance(paths) -> Path:
    loja = JsonPerformanceSnapshotStore(cache_dir=paths.legacy_root)
    loja.gravar(_snapshot())
    return loja.caminho


def _migrar_performance(runtime, paths, *, cutover: bool = True):
    servico = PerformanceMigrationService(
        runtime.manager, paths, runtime.backup
    )
    servico.importar_legado()
    if not cutover:
        servico.validar_equivalencia()
        return servico
    assert servico.validar_equivalencia().passed
    servico.executar_cutover()
    return servico


def _envelhecer(runtime, dominio: str, dias: float = 40) -> None:
    antigo = datetime.now(UTC) - timedelta(days=dias)
    with runtime.manager.write_transaction() as conn:
        conn.execute(
            "UPDATE cutover_state SET updated_at = ? WHERE domain = ?",
            (antigo.isoformat(), dominio),
        )
        linha = conn.execute(
            "SELECT backup_path FROM cutover_state WHERE domain = ?",
            (dominio,),
        ).fetchone()
    if linha and linha[0]:
        caminho = Path(str(linha[0]))
        if caminho.exists():
            ts = antigo.timestamp()
            os.utime(caminho, (ts, ts))


def _servico(runtime, paths, gateways=None) -> HousekeepingService:
    return HousekeepingService(runtime.manager, paths, gateways or {})


class TestElegibilidadeSegura:
    def test_ttl_antes_e_depois_e_dry_run(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        servico = _servico(runtime, paths)
        dentro = servico.executar(dry_run=True, espera_lock=1)
        assert alvo.exists()
        assert dentro["removidos"] == 0
        assert any(
            item["motivo"] == "dentro_do_ttl" for item in dentro["itens"]
        )
        _envelhecer(runtime, "performance")
        dry = _servico(runtime, paths).executar(dry_run=True, espera_lock=1)
        assert alvo.exists()
        assert dry["removidos"] == 0
        assert "performance/latest.json" in dry["elegiveis"]
        assert any(
            item["motivo"] == "elegivel_dry_run" for item in dry["itens"]
        )
        removidos = _servico(runtime, paths).executar(
            dry_run=False, espera_lock=1
        )
        assert not alvo.exists()
        assert removidos["removidos"] == 1
        assert not (paths.legacy_root / "performance").exists()
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT status, dry_run, removidos FROM housekeeping_runs "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
            item = conn.execute(
                "SELECT acao, motivo FROM housekeeping_items "
                "WHERE caminho_relativo = ? ORDER BY id DESC LIMIT 1",
                ("performance/latest.json",),
            ).fetchone()
        assert linha[0] == "completed"
        assert linha[1] == 0
        assert linha[2] == 1
        assert item == ("removido", "ttl_vencido")

    def test_ttl_configuravel_com_minimo(self, runtime, paths):
        paths.config_path.parent.mkdir(parents=True, exist_ok=True)
        paths.config_path.write_text(
            json.dumps({"persistence": {"raw_ttl_days": 0}}),
            encoding="utf-8",
        )
        ttl, _ = ler_config_persistence(paths)
        assert ttl == TTL_MINIMO_DIAS
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance", dias=0.5)
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert alvo.exists()
        assert any(
            item["motivo"] == "dentro_do_ttl" for item in rel["itens"]
        )
        _envelhecer(runtime, "performance", dias=3)
        rel2 = _servico(runtime, paths).executar(dry_run=False)
        assert not alvo.exists()
        assert rel2["removidos"] == 1

    def test_dominio_em_legacy_nao_remove(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths, cutover=False)
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert alvo.exists()
        assert any(
            item["motivo"] == "dominio_em_legacy"
            for item in rel["itens"]
        )

    def test_hash_divergente_nao_remove(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        JsonPerformanceSnapshotStore(cache_dir=paths.legacy_root).gravar(
            _snapshot(99.0)
        )
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert alvo.exists()
        assert any(
            item["motivo"] == "hash_divergente" for item in rel["itens"]
        )

    def test_arquivo_referenciado_nao_remove(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO documento "
                "(escopo, chave_estavel, tipo, criado_em, atualizado_em) "
                "VALUES ('documentos:XPML11', 'performance/latest.json', "
                "'documento', '2026-01-01', '2026-01-01')"
            )
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert alvo.exists()
        assert any(
            item["motivo"] == "referenciado_no_banco"
            for item in rel["itens"]
        )

    def test_sem_backup_verificado_nao_remove(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        with runtime.manager.connection() as conn:
            backup = conn.execute(
                "SELECT backup_path FROM cutover_state WHERE domain = 'performance'"
            ).fetchone()[0]
        Path(str(backup)).unlink()
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert alvo.exists()
        assert any(
            item["motivo"] == "sem_backup_verificado"
            for item in rel["itens"]
        )

    def test_path_fora_da_raiz_logica_nao_remove(self, runtime, paths):
        _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        externo = paths.legacy_root.parent / f"fora-{paths.legacy_root.name}.json"
        externo.write_text(json.dumps(_snapshot()), encoding="utf-8")
        link = paths.legacy_root / "performance" / "evil.json"
        link.symlink_to(externo)
        rel = _servico(runtime, paths).executar(dry_run=True)
        assert link.exists()
        assert externo.exists()
        assert any(
            item["caminho_relativo"] == "performance/evil.json"
            and item["motivo"] == "fora_da_raiz"
            for item in rel["itens"]
        )
        externo.unlink()

    def test_reexecucao_idempotente(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        assert _servico(runtime, paths).executar(dry_run=False)["removidos"] == 1
        assert not alvo.exists()
        segundo = _servico(runtime, paths).executar(dry_run=False)
        assert segundo["removidos"] == 0
        with runtime.manager.connection() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM housekeeping_items "
                "WHERE caminho_relativo = 'performance/latest.json' "
                "AND acao = 'removido'"
            ).fetchone()[0] == 1

    def test_falha_por_item_mantem_retry(self, runtime, paths, monkeypatch):
        _preparar_performance(paths)
        cache = JsonPerformanceCache(cache_dir=paths.legacy_root)
        cache.registrar(_chave(), _resultado())
        arquivo_cache = cache._path_for(_chave())
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        original = Path.unlink

        def falha(self, *args, **kwargs):
            if self.name == "latest.json":
                raise OSError("arquivo em uso")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "unlink", falha)
        rel = _servico(runtime, paths).executar(dry_run=False)
        monkeypatch.undo()
        assert rel["falhas"] == 1
        assert rel["removidos"] == 1
        assert (paths.legacy_root / "performance" / "latest.json").exists()
        assert not arquivo_cache.exists()
        retry = _servico(runtime, paths).executar(dry_run=False)
        assert retry["removidos"] == 1
        assert not (paths.legacy_root / "performance" / "latest.json").exists()

    def test_grupos_protegidos_preservados(self, runtime, paths):
        raiz = paths.legacy_root
        protegidos = {
            "config.json": "configuracao",
            "documento.pdf": "original",
            "cvm/2026/metadata.json": "cvm_bruta",
            "bdr/X/2026/01/aviso.pdf": "original_bdr",
            "flowscope.acao.lock": "lock",
            "backups/old.db": "backup",
            "logs/app.log": "log",
            "fundamentus_proventos_1.json": "cache_rev_provider",
            "outro_arquivo.json": "fora_allowlist",
        }
        for rel in protegidos:
            caminho = raiz / rel
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text("conteudo", encoding="utf-8")
        rel = _servico(runtime, paths).executar(dry_run=True)
        for caminho_rel in protegidos:
            assert (raiz / caminho_rel).exists()
        motivos = {
            item["caminho_relativo"]: item["motivo"] for item in rel["itens"]
        }
        for caminho_rel, grupo in protegidos.items():
            assert motivos.get(caminho_rel) == f"protegido:{grupo}"


class TestBackfill:
    def test_arquivo_pendente_importado_antes_da_limpeza(self, runtime, paths):
        _preparar_performance(paths)
        servico_migracao = _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        cache = JsonPerformanceCache(cache_dir=paths.legacy_root)
        chave = _chave(("HGLG11", "XPML11"))
        cache.registrar(chave, _resultado(2.0))
        arquivo = cache._path_for(chave)
        housekeeping = _servico(
            runtime, paths, {"performance": servico_migracao}
        )
        rel = housekeeping.executar(dry_run=False)
        assert not arquivo.exists()
        assert any(
            item["caminho_relativo"] == f"performance/{arquivo.name}"
            and item["acao"] == "removido"
            for item in rel["itens"]
        )
        repo = PerformanceRepository(runtime.manager)
        assert repo.obter_cache(chave) == _resultado(2.0)
        with runtime.manager.connection() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM housekeeping_items WHERE acao = 'backfill'"
            ).fetchone()[0] >= 1

    def test_falha_de_backfill_bloqueia_remocao(self, runtime, paths):
        _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        cache = JsonPerformanceCache(cache_dir=paths.legacy_root)
        chave = _chave(("HGLG11", "XPML11"))
        cache.registrar(chave, _resultado(2.0))
        arquivo = cache._path_for(chave)

        class _GatewayFalha:
            def importar_legado(self):
                raise RuntimeError("falha simulada")

            def validar_equivalencia(self):
                raise RuntimeError("não deveria validar")

        rel = _servico(
            runtime, paths, {"performance": _GatewayFalha()}
        ).executar(dry_run=False)
        assert arquivo.exists()
        assert any(
            item["caminho_relativo"] == f"performance/{arquivo.name}"
            and item["motivo"] == "backfill_falhou"
            for item in rel["itens"]
        )

    def test_fonte_fora_de_dominio_suportado_nao_migra(self, runtime, paths):
        fora = paths.legacy_root / "outra_fonte.json"
        fora.write_text(json.dumps({"x": 1}), encoding="utf-8")
        rel = _servico(runtime, paths).executar(dry_run=False)
        assert fora.exists()
        assert any(
            item["caminho_relativo"] == "outra_fonte.json"
            and item["motivo"] == "protegido:fora_allowlist"
            for item in rel["itens"]
        )


class TestAutomaticoELock:
    def test_automatico_sem_dominio_sqlite_nao_remove(self, runtime, paths):
        alvo = _preparar_performance(paths)
        rel = _servico(runtime, paths).executar(
            dry_run=False, espera_lock=0, automatico=True
        )
        assert rel["motivo"] == "sem_dominio_sqlite"
        assert alvo.exists()

    def test_automatico_remove_uma_vez_e_respeita_janela(
        self, runtime, paths
    ):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        primeiro = _servico(runtime, paths).executar(
            dry_run=False, espera_lock=0, automatico=True
        )
        assert primeiro["removidos"] == 1
        assert not alvo.exists()
        segundo = _servico(runtime, paths).executar(
            dry_run=False, espera_lock=0, automatico=True
        )
        assert segundo["motivo"] == "janela_vigente"

    def test_automatico_bloqueado_quando_lock_ocupado(self, runtime, paths):
        alvo = _preparar_performance(paths)
        _migrar_performance(runtime, paths)
        _envelhecer(runtime, "performance")
        segurou = threading.Event()
        soltar = threading.Event()
        lock = ActionLock(caminho=caminho_lock_global(paths.cache_dir))

        def segurar():
            lock.adquirir(esperar=2)
            segurou.set()
            soltar.wait(timeout=3)
            lock.liberar()

        thread = threading.Thread(target=segurar)
        thread.start()
        assert segurou.wait(timeout=2)
        try:
            rel = _servico(runtime, paths).executar(
                dry_run=False, espera_lock=0, automatico=True
            )
        finally:
            soltar.set()
            thread.join(timeout=3)
        assert rel["bloqueado"] is True
        assert rel["motivo"] == "operacao_em_andamento"
        assert alvo.exists()


class TestCliHousekeeping:
    def test_parser_aceita_dry_run(self):
        args = build_parser().parse_args(
            ["persistencia", "housekeeping", "--dry-run", "--pretty"]
        )
        assert args.operacao == "housekeeping"
        assert args.dry_run is True
        assert args.pretty is True

    def test_relatorio_json(self, monkeypatch, capsys):
        servico = type(
            "_S",
            (),
            {
                "executar": lambda self, **kwargs: {
                    "sucesso": True,
                    "dry_run": kwargs["dry_run"],
                    "removidos": 0,
                }
            },
        )()
        fake_nucleo = type("_N", (), {"housekeeping_service": servico})()
        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: fake_nucleo,
        )
        args = argparse.Namespace(
            comando="persistencia",
            operacao="housekeeping",
            pretty=False,
            dry_run=True,
            esperar=0.0,
        )
        cli_persistencia.executar_persistencia(args)
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert payload["dry_run"] is True
