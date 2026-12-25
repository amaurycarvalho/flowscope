from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flowscope.infrastructure.persistence.retention_service import (
    ALVOS_RETENCAO,
    RetentionService,
)

AGORA = datetime(2026, 3, 1, tzinfo=UTC)
ANTIGO = (AGORA - timedelta(days=60)).isoformat()
RECENTE = (AGORA - timedelta(days=1)).isoformat()


def _inserir_import_run(
    runtime,
    *,
    domain: str,
    dataset: str,
    source: str,
    status: str,
    started: str,
) -> int:
    with runtime.manager.write_transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO import_runs "
            "(domain, dataset, source, data_type, status, started_at, "
            "finished_at, app_version) VALUES (?, ?, ?, 'x', ?, ?, ?, '1')",
            (domain, dataset, source, status, started, started),
        )
        return int(cursor.lastrowid)


def _inserir_performance_cache(
    runtime, chave: str, atualizado: str
) -> None:
    with runtime.manager.write_transaction() as conn:
        conn.execute(
            "INSERT INTO performance_cache "
            "(chave, schema_version, indice, ref_date, period_days, "
            "sampling_method, tickers_key, return_basis, hash_conteudo, "
            "cached_at, atualizado_em) VALUES "
            "(?, 1, 'IFIX', '2026-01-01', 30, 'x', ?, 'total', 'h', ?, ?)",
            (chave, chave, atualizado, atualizado),
        )
        conn.execute(
            "INSERT INTO performance_cache_ticker "
            "(chave, benchmark, ticker, ticker_return, index_return, "
            "excess_pp, observations) VALUES (?, 'IFIX', 'A', 1, 1, 0, 1)",
            (chave,),
        )


def _inserir_cache_estado(
    runtime, chave: str, cached_at: str, payload_relativo: str | None
) -> None:
    with runtime.manager.write_transaction() as conn:
        conn.execute(
            "INSERT INTO cache_estado "
            "(chave, dominio, dataset, cached_at, payload_relativo, "
            "atualizado_em) VALUES (?, 'mercado', 'portfolio', ?, ?, ?)",
            (chave, cached_at, payload_relativo, cached_at),
        )


def _inserir_housekeeping(
    runtime, *, dry_run: bool, started_at: str
) -> int:
    with runtime.manager.write_transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO housekeeping_runs "
            "(started_at, status, dry_run, ttl_days) "
            "VALUES (?, 'completed', ?, 30)",
            (started_at, 1 if dry_run else 0),
        )
        run_id = int(cursor.lastrowid)
        conn.execute(
            "INSERT INTO housekeeping_items "
            "(run_id, dominio, caminho_relativo, acao, criado_em) "
            "VALUES (?, 'performance', ?, 'removido', ?)",
            (run_id, f"ensaio/{run_id}.json", started_at),
        )
        return run_id


def _preparar_cenario(runtime, paths):
    antigo_id = _inserir_import_run(
        runtime,
        domain="mercado",
        dataset="cotacoes",
        source="b3",
        status="completed",
        started=ANTIGO,
    )
    mais_novo_id = _inserir_import_run(
        runtime,
        domain="mercado",
        dataset="cotacoes",
        source="b3",
        status="completed",
        started=RECENTE,
    )
    unico_antigo_id = _inserir_import_run(
        runtime,
        domain="fundamentos",
        dataset="fundamentos",
        source="legado",
        status="completed",
        started=ANTIGO,
    )
    running_id = _inserir_import_run(
        runtime,
        domain="mercado",
        dataset="cotacoes",
        source="outra",
        status="running",
        started=ANTIGO,
    )
    with runtime.manager.write_transaction() as conn:
        conn.execute(
            "INSERT INTO import_items "
            "(domain, dataset, natural_key, content_hash, run_id, updated_at) "
            "VALUES ('mercado', 'cotacoes', 'k1', 'h1', ?, ?)",
            (antigo_id, ANTIGO),
        )
    _inserir_performance_cache(runtime, "cache-antigo", ANTIGO)
    _inserir_performance_cache(runtime, "cache-recente", RECENTE)
    payloads = paths.cache_dir / "cache_estado_payloads"
    payloads.mkdir(parents=True, exist_ok=True)
    payload_valido = payloads / "valido.json"
    payload_valido.write_text("{}", encoding="utf-8")
    payload_vencido = payloads / "vencido.json"
    payload_vencido.write_text("{}", encoding="utf-8")
    _inserir_cache_estado(
        runtime, "cache-velho", ANTIGO, "cache_estado_payloads/vencido.json"
    )
    _inserir_cache_estado(
        runtime, "cache-orfao", RECENTE, "cache_estado_payloads/ausente.json"
    )
    _inserir_cache_estado(
        runtime, "cache-valido", RECENTE, "cache_estado_payloads/valido.json"
    )
    dry_run_id = _inserir_housekeeping(
        runtime, dry_run=True, started_at=ANTIGO
    )
    real_id = _inserir_housekeeping(
        runtime, dry_run=False, started_at=ANTIGO
    )
    with runtime.manager.write_transaction() as conn:
        conn.execute(
            "INSERT INTO instrumento (criado_em, atualizado_em) "
            "VALUES ('t', 't')"
        )
        instrumento_id = conn.execute(
            "SELECT MAX(id) FROM instrumento"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO fundamento_observacao "
            "(instrumento_id, data, schema_version, completa, payload_json) "
            "VALUES (?, '2020-01-01', 1, 1, '{}')",
            (instrumento_id,),
        )
        conn.execute(
            "INSERT INTO snapshot_analitico "
            "(hash, tipo, schema_version, payload_json, criado_em) "
            "VALUES ('h', 'tipo', 'v1', '{}', ?)",
            (ANTIGO,),
        )
    return {
        "antigo_id": antigo_id,
        "mais_novo_id": mais_novo_id,
        "unico_antigo_id": unico_antigo_id,
        "running_id": running_id,
        "dry_run_id": dry_run_id,
        "real_id": real_id,
        "payload_vencido": payload_vencido,
        "payload_valido": payload_valido,
    }


def _servico(runtime, paths) -> RetentionService:
    return RetentionService(
        runtime.manager, paths, now=lambda: AGORA
    )


class TestAllowlist:
    def test_allowlist_explicita_e_protege_dominios(self):
        ids = {alvo.id for alvo in ALVOS_RETENCAO}
        assert ids == {
            "import_runs_concluidas",
            "performance_cache_obsoleto",
            "housekeeping_dry_run_antigo",
            "cache_estado_vencido_ou_orfao",
        }
        tabelas = {
            getattr(alvo, "tabela", None) for alvo in ALVOS_RETENCAO
        }
        assert "import_items" not in tabelas
        assert "fundamento_observacao" not in tabelas
        assert "analise_resultado" not in tabelas


class TestSimulacaoERemocao:
    def test_dry_run_nao_remove_e_lista_por_alvo(self, runtime, paths):
        cenario = _preparar_cenario(runtime, paths)
        relatorio = _servico(runtime, paths).executar(dry_run=True)
        assert relatorio["sucesso"] is True
        assert relatorio["dry_run"] is True
        assert relatorio["total_removidos"] == 0
        assert relatorio["total_candidatos"] >= 4
        ids = {item["id"] for item in relatorio["alvos"]}
        assert "import_runs_concluidas" in ids
        assert cenario["payload_vencido"].exists()
        with runtime.manager.connection() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM import_runs WHERE id = ?",
                (cenario["antigo_id"],),
            ).fetchone()[0] == 1

    def test_remocao_em_lotes_preserva_importacoes_e_historico(
        self, runtime, paths
    ):
        cenario = _preparar_cenario(runtime, paths)
        servico = RetentionService(
            runtime.manager,
            paths,
            now=lambda: AGORA,
            batch_size=1,
        )
        relatorio = servico.executar(dry_run=False)
        assert relatorio["sucesso"] is True
        with runtime.manager.connection() as conn:
            ids = {
                linha[0]
                for linha in conn.execute("SELECT id FROM import_runs")
            }
            assert cenario["antigo_id"] not in ids
            assert cenario["mais_novo_id"] in ids
            assert cenario["unico_antigo_id"] in ids
            assert cenario["running_id"] in ids
            assert conn.execute(
                "SELECT COUNT(*) FROM import_items "
                "WHERE natural_key = 'k1'"
            ).fetchone()[0] == 1
            assert conn.execute(
                "SELECT COUNT(*) FROM performance_cache "
                "WHERE chave = 'cache-antigo'"
            ).fetchone()[0] == 0
            assert conn.execute(
                "SELECT COUNT(*) FROM performance_cache_ticker "
                "WHERE chave = 'cache-antigo'"
            ).fetchone()[0] == 0
            assert conn.execute(
                "SELECT COUNT(*) FROM performance_cache "
                "WHERE chave = 'cache-recente'"
            ).fetchone()[0] == 1
            chaves_cache = {
                linha[0]
                for linha in conn.execute("SELECT chave FROM cache_estado")
            }
            assert chaves_cache == {"cache-valido"}
            hk_ids = {
                linha[0]
                for linha in conn.execute("SELECT id FROM housekeeping_runs")
            }
            assert cenario["dry_run_id"] not in hk_ids
            assert cenario["real_id"] in hk_ids
            assert conn.execute(
                "SELECT COUNT(*) FROM housekeeping_items WHERE run_id = ?",
                (cenario["dry_run_id"],),
            ).fetchone()[0] == 0
            assert conn.execute(
                "SELECT COUNT(*) FROM housekeeping_items WHERE run_id = ?",
                (cenario["real_id"],),
            ).fetchone()[0] == 1
            assert conn.execute(
                "SELECT COUNT(*) FROM fundamento_observacao"
            ).fetchone()[0] == 1
            assert conn.execute(
                "SELECT COUNT(*) FROM snapshot_analitico"
            ).fetchone()[0] == 1
        assert not cenario["payload_vencido"].exists()
        assert cenario["payload_valido"].exists()


class TestLoggingRetencao:
    def test_execucao_registra_info(self, runtime, paths, caplog):
        _preparar_cenario(runtime, paths)
        with caplog.at_level(logging.INFO, logger="flowscope"):
            _servico(runtime, paths).executar(dry_run=False)
        assert any(
            "Retenção concluída" in rec.message for rec in caplog.records
        )

    def test_nada_a_fazer_fica_em_debug(self, runtime, paths, caplog):
        with caplog.at_level(logging.DEBUG, logger="flowscope"):
            relatorio = _servico(runtime, paths).executar(dry_run=False)
        assert relatorio["total_candidatos"] == 0
        assert any(
            "nada a fazer" in rec.message for rec in caplog.records
        )

    def test_falha_registra_error(self, runtime, paths, monkeypatch, caplog):
        servico = _servico(runtime, paths)
        monkeypatch.setattr(
            servico,
            "_contar",
            lambda *_args, **_kwargs: (_ for _ in ()).throw(
                RuntimeError("falha")
            ),
        )
        with caplog.at_level(logging.ERROR, logger="flowscope"):
            relatorio = servico.executar(dry_run=False)
        assert relatorio["sucesso"] is False
        assert relatorio["falhas"] >= 1
        assert any(
            "Falha na retenção" in rec.message for rec in caplog.records
        )
