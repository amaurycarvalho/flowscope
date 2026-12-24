"""Testes da persistência dos motores analíticos (Etapa 4)."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from flowscope.application.analytics_ports import (
    CACHE_FINGERPRINT_DIVERGENTE,
    CACHE_HIT,
    CACHE_PERFIL_DIVERGENTE,
    CACHE_SEM_FINGERPRINT,
    CACHE_VERSAO_DIVERGENTE,
    ORIGEM_IMPORTADO,
    PERFIL_COMPLETO,
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
    RegistroResultado,
    SnapshotAnalitico,
)
from flowscope.application.analytics_read_model import (
    ReadModelEvolucao,
    ler_historico_persistido,
    ler_resultado_persistido,
    listar_resultados_persistidos,
)
from flowscope.application.analytics_read_through import (
    ServicoReadThroughAnalitico,
)
from flowscope.application.fundamental_simplificado.perfis import (
    ProvedorPerfisFundamental,
)
from flowscope.application.migrar_motores_analiticos import (
    MigrarMotoresAnaliticosUseCase,
)
from flowscope.domain.fundamental.codec import serializar_resultado
from flowscope.domain.fundamental.models import ResultadoAvaliacao
from flowscope.domain.fundamental_simplificado.codec import (
    serializar_avaliacao_simplificada,
)
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    AvaliacaoSimplificada,
)
from flowscope.domain.persistence import (
    DOMINIO_MOTORES_ANALITICOS,
    FONTE_ALIAS_MOTORES_ANALITICOS,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.fundamental.rating_store import (
    JsonFundamentalRatingStore,
)
from flowscope.infrastructure.fundamental_simplificado.rating_store import (
    JsonFundamentalSimplificadoStore,
)
from flowscope.infrastructure.persistence.analytics_codecs import (
    AnalyticsCodec,
    hash_snapshot,
    payload_snapshot_json,
    snapshot_de_payload,
)
from flowscope.infrastructure.persistence.analytics_decimals import (
    ANALYTICS_DECIMAL_FIELDS,
    analytics_codec,
    default_analytics_inventory,
)
from flowscope.infrastructure.persistence.analytics_equivalence import (
    AnalyticsEquivalenceValidator,
)
from flowscope.infrastructure.persistence.analytics_gate import (
    GatedFundamentalRatingStore,
    GatedFundamentalSimplificadoStore,
    ResultadoCompletoSQLiteStore,
    ResultadoSimplificadoSQLiteStore,
)
from flowscope.infrastructure.persistence.analytics_importers import (
    AnalyticsLegacyImporter,
    importar_motores_legado,
    registros_motores_analiticos,
)
from flowscope.infrastructure.persistence.analytics_migration import (
    MotoresAnaliticosMigrationService,
)
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
    LinhaAnalitica,
)
from flowscope.infrastructure.persistence.bootstrap import (
    initialize_persistence,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
    PersistenceMigrationError,
)
from flowscope.infrastructure.persistence.migrations.definitions import (
    default_migrations,
    MIGRATION_ANALYTICS_SNAPSHOTS,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    Migration,
    MigrationRunner,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.presentation import cli_persistencia
from flowscope.presentation.composicao import montar_nucleo
from flowscope.presentation.gui import evolucao_job
from flowscope.presentation.gui.charts.mapa_mental_avaliacao import (
    ler_avaliacao_perfil,
)

_ROOT = Path(__file__).resolve().parents[3]
_AGORA = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
_REF = date(2026, 9, 4)


def _completo(
    ticker: str = "TEST3",
    preco: Decimal | None = Decimal("10"),
    *,
    data: date = _REF,
    hash_entradas: str = "fp-completo",
    schema_version: int = 1,
) -> ResultadoAvaliacao:
    return ResultadoAvaliacao(
        ticker=ticker,
        classe="ACAO",
        subtipo="",
        setor="Comércio",
        data_referencia=data,
        preco_referencia=preco,
        hash_entradas=hash_entradas,
        execution_id="exec-completo",
        created_at=_AGORA,
        schema_version=schema_version,
    )


def _simples(
    ticker: str = "TEST3",
    preco: Decimal | None = Decimal("10"),
    *,
    data: date = _REF,
    hash_entradas: str = "fp-simple",
    schema_version: str = "GB_SIMPLE_RESULT_V1",
) -> AvaliacaoSimplificada:
    return AvaliacaoSimplificada(
        ticker=ticker,
        classe="ACAO",
        subtipo="",
        perfil=PERFIL_SIMPLIFICADO,
        setor="Comércio",
        data_referencia=data,
        data_avaliacao=_AGORA,
        preco_referencia=preco,
        execution_id="exec-simples",
        hash_entradas=hash_entradas,
        config_fingerprint="cfg-1",
        schema_version=schema_version,
        created_at=_AGORA,
    )


def _seed_motores(root: Path) -> None:
    completo = root / "fundamental-ratings"
    simples = root / "fundamental-ratings-simple"
    completo.mkdir(parents=True)
    simples.mkdir(parents=True)
    linhas_teste = [
        serializar_resultado(
            _completo("TEST3", Decimal("10"), data=date(2026, 9, 1), hash_entradas="fp-1")
        ),
        serializar_resultado(
            _completo("TEST3", Decimal("0"), data=_REF, hash_entradas="")
        ),
    ]
    (completo / "TEST3.jsonl").write_text(
        "\n".join(linhas_teste) + "\n", encoding="utf-8"
    )
    (completo / "VALE3.jsonl").write_text(
        serializar_resultado(
            _completo("VALE3", None, data=_REF, hash_entradas="fp-v")
        )
        + "\n",
        encoding="utf-8",
    )
    (simples / "TEST3.jsonl").write_text(
        serializar_avaliacao_simplificada(
            _simples("TEST3", Decimal("5.25"), hash_entradas="fp-s")
        )
        + "\n",
        encoding="utf-8",
    )


@pytest.fixture
def ambiente(tmp_path: Path):
    _seed_motores(tmp_path)
    paths = DataPaths.for_injected_cache(tmp_path)
    runtime = initialize_persistence(paths, app_version="test")
    return tmp_path, paths, runtime


class TestMatrizDecimalAnalitica:
    def test_inventario_corresponde_ao_documento(self):
        documento = (_ROOT / "docs" / "misc" / "persistence.md").read_text(
            encoding="utf-8"
        )
        inventory = default_analytics_inventory()
        matriz = {
            f"{item['table']}.{item['field']}": item
            for item in inventory.matrix()
        }
        esperados = {
            f"{spec.table}.{spec.field}"
            for spec in ANALYTICS_DECIMAL_FIELDS
        }
        assert set(matriz) == esperados
        for chave in esperados:
            assert f"`{chave}`" in documento
            assert matriz[chave]["unit"]
            assert matriz[chave]["rounding_policy"] == "none"

    def test_preco_escalado_e_float_rejeitado(self):
        codec = analytics_codec()
        assert codec.encode(
            "analise_resultado", "preco_referencia", Decimal("12.34")
        ) == 1234
        assert codec.decode(
            "analise_resultado", "preco_referencia", 1234
        ) == Decimal("12.34")
        with pytest.raises(PersistenceDecimalError):
            codec.encode("analise_resultado", "preco_referencia", 1.5)
        with pytest.raises(PersistenceDecimalError):
            codec.encode(
                "analise_resultado", "preco_referencia", Decimal("1.234")
            )


class TestMigracoesAnaliticas:
    def test_banco_vazio_upgrade_idempotente_e_tabelas(self, tmp_path: Path):
        paths = DataPaths.for_injected_cache(tmp_path)
        antigo = initialize_persistence(
            paths, app_version="test", migrations=default_migrations()[:8]
        )
        assert antigo.schema_version == 8
        atual = initialize_persistence(paths, app_version="test")
        assert atual.schema_version == 10
        assert atual.migrations.run() == ()
        with atual.manager.connection() as conn:
            tabelas = {
                str(linha[0])
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert {"snapshot_analitico", "analise_resultado"} <= tabelas

    def test_checksum_divergente_reprova(self, tmp_path: Path):
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        alterada = Migration(
            id=MIGRATION_ANALYTICS_SNAPSHOTS.id,
            version=MIGRATION_ANALYTICS_SNAPSHOTS.version,
            description="alterada",
            sql=MIGRATION_ANALYTICS_SNAPSHOTS.sql + "\n-- divergente\n",
        )
        migrations = tuple(
            alterada if m.id == MIGRATION_ANALYTICS_SNAPSHOTS.id else m
            for m in default_migrations()
        )
        runner = MigrationRunner(runtime.manager, migrations)
        with pytest.raises(PersistenceMigrationError):
            runner.run()

    def test_migracao_invalida_faz_rollback_ate_a_versao_anterior(
        self, tmp_path: Path
    ):
        paths = DataPaths.for_injected_cache(tmp_path)
        ruim = Migration(
            id="0011_ruim",
            version=11,
            description="inválida",
            sql="CREATE TABLE parcial_analitico (id INTEGER); SELECT * FROM nao_existe;",
        )
        with pytest.raises(PersistenceMigrationError):
            initialize_persistence(
                paths,
                app_version="test",
                migrations=(*default_migrations(), ruim),
            )
        runtime = initialize_persistence(paths, app_version="test")
        assert runtime.schema_version == 10
        with runtime.manager.connection() as conn:
            existe = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='parcial_analitico'"
            ).fetchone()
        assert existe is None

    def test_imutabilidade_de_snapshot_e_resultado(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO snapshot_analitico "
                "(hash, tipo, schema_version, payload_json, criado_em) "
                "VALUES ('h', 'universo', '1', '{}', 'x')"
            )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute("UPDATE snapshot_analitico SET payload_json = '{}'")
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute("DELETE FROM snapshot_analitico")
        repo = AnalyticsRepository(runtime.manager)
        repo.anexar(
            repo.codec.registro_de_resultado(_completo(), ticker="TEST3")
        )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute("UPDATE analise_resultado SET status = 'x'")
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute("DELETE FROM analise_resultado")


class TestCodecsAnaliticos:
    def test_round_trip_completo_e_simplificado(self):
        codec = AnalyticsCodec()
        for resultado in (_completo(), _simples()):
            registro = codec.registro_de_resultado(resultado)
            payload = codec.serializar_resultado(resultado)
            decodificado = codec.decodificar_payload(
                registro.tipo_analise, payload
            )
            assert decodificado == resultado

    def test_float_rejeitado_no_resultado(self):
        codec = AnalyticsCodec()
        resultado = replace(_completo(), preco_referencia=1.5)
        with pytest.raises(PersistenceDecimalError):
            codec.serializar_resultado(resultado)

    def test_versao_antiga_de_payload_preservada(self):
        codec = AnalyticsCodec()
        antigo = _simples(schema_version="GB_SIMPLE_RESULT_V0")
        payload = serializar_avaliacao_simplificada(antigo)
        registro = codec.serializar_para_tipo(TIPO_GB_SIMPLE, payload)
        assert registro.schema_version == "GB_SIMPLE_RESULT_V0"
        assert registro.origem == ORIGEM_IMPORTADO
        assert registro.resultado == antigo

    def test_snapshot_hash_deterministico_e_round_trip_exato(self):
        payload = {
            "universo": "IBOV",
            "data": date(2026, 9, 4),
            "peso": Decimal("12.3400"),
            "captura": _AGORA,
            "itens": ("A", "B"),
        }
        h1 = hash_snapshot("universo", "1", payload)
        h2 = hash_snapshot("universo", "1", payload)
        assert h1 == h2
        assert hash_snapshot("universo", "1", {**payload, "universo": "IFIX"}) != h1
        texto = payload_snapshot_json(payload)
        snapshot = snapshot_de_payload(
            texto,
            tipo="universo",
            schema_version="1",
            hash_snapshot=h1,
        )
        assert snapshot.payload["peso"] == Decimal("12.34")
        assert snapshot.payload["data"] == date(2026, 9, 4)
        assert snapshot.payload["captura"] == _AGORA
        with pytest.raises(PersistenceDecimalError):
            payload_snapshot_json({"valor": 1.5})


class TestRepositorioAnalitico:
    def _repo(self, runtime):
        return AnalyticsRepository(runtime.manager, now=lambda: _AGORA)

    def _registrar(self, repo, resultado, *, origem="calculo", **kwargs):
        registro = repo.codec.registro_de_resultado(
            resultado, origem=origem, **kwargs
        )
        return repo.anexar(registro)

    def test_append_only_isolamento_e_leitura_por_data(self, runtime):
        repo = self._repo(runtime)
        r1 = _completo("TEST3", Decimal("10"), data=date(2026, 9, 1))
        r2 = _completo("TEST3", Decimal("9"), data=_REF)
        self._registrar(repo, r1)
        self._registrar(repo, r2)
        self._registrar(repo, _simples("TEST3", Decimal("5")))
        assert repo.contar_resultados() == 3
        versao = repo.codec.adapter_de(r2).metadados(r2).versao_algoritmo
        atual = repo.obter_corrente(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
        )
        assert atual.resultado == r2
        anterior = repo.obter_corrente(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            data_referencia=date(2026, 9, 2),
        )
        assert anterior.resultado == r1
        historico = repo.historico(
            "TEST3", tipo_analise=TIPO_GRAHAM_BUFFETT
        )
        assert [item.resultado for item in historico] == [r1, r2]
        simples = repo.historico("TEST3", tipo_analise=TIPO_GB_SIMPLE)
        assert [item.resultado for item in simples] == [
            _simples("TEST3", Decimal("5"))
        ]

    def test_versoes_e_perfis_distintos_e_invalido_como_ausencia(self, runtime):
        repo = self._repo(runtime)
        base = _completo("TEST3", Decimal("10"), hash_entradas="fp-1")
        self._registrar(repo, base)
        outra_versao = replace(base, engine_version="GB_ENGINE_V2")
        self._registrar(repo, outra_versao)
        assert repo.contar_resultados() == 2
        versao_base = repo.codec.adapter_de(base).metadados(base).versao_algoritmo
        versao_nova = (
            repo.codec.adapter_de(outra_versao)
            .metadados(outra_versao)
            .versao_algoritmo
        )
        assert versao_base != versao_nova
        assert repo.obter_corrente(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao_base,
        ).resultado == base
        assert repo.obter_corrente(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao_nova,
        ).resultado == outra_versao
        instrumento_id = repo.identificar("TEST3")
        assert instrumento_id is not None
        registro = repo.codec.registro_de_resultado(
            replace(base, ticker="OUTRO"), ticker="OUTRO"
        )
        repo.anexar(registro)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) "
                "VALUES ('x', 'x')"
            )
            ruim_id = int(
                conn.execute(
                    "SELECT id FROM instrumento ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]
            )
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                "VALUES (?, 'ticker', 'RUIM', 'TESTE', 'x', 'x')",
                (ruim_id,),
            )
            conn.execute(
                "INSERT INTO analise_resultado ("
                "instrumento_id, ticker_observado, tipo_analise, perfil, "
                "versao_algoritmo, data_referencia, fingerprint_entradas, "
                "status, schema_version, origem, preco_referencia, payload_json, "
                "executado_em, created_at, snapshot_hash"
                ") VALUES (?, 'RUIM', 'graham_buffett', 'gb_complete_v1', "
                "'v', '2026-09-04', NULL, 'available', '1', 'calculo', NULL, "
                "'{corrompido', NULL, 'x', NULL)",
                (ruim_id,),
            )
        assert (
            repo.obter_corrente(
                "OUTRO",
                tipo_analise=TIPO_GRAHAM_BUFFETT,
                perfil=PERFIL_COMPLETO,
                versao_algoritmo=(
                    repo.codec.adapter_de(base).metadados(base).versao_algoritmo
                ),
            ).resultado
            == replace(base, ticker="OUTRO")
        )
        assert (
            repo.obter_corrente(
                "RUIM",
                tipo_analise=TIPO_GRAHAM_BUFFETT,
                perfil=PERFIL_COMPLETO,
                versao_algoritmo="v",
            )
            is None
        )

    def test_snapshot_idempotente_diferente_gera_novo_e_invalido_ausente(
        self, runtime
    ):
        repo = self._repo(runtime)
        s1 = SnapshotAnalitico("universo", "1", {"universo": "IBOV", "x": Decimal("1.50")})
        h1 = repo.registrar_snapshot(s1)
        assert repo.registrar_snapshot(s1) == h1
        assert repo.contar_snapshots() == 1
        s2 = SnapshotAnalitico("universo", "1", {"universo": "IFIX", "x": Decimal("1.50")})
        h2 = repo.registrar_snapshot(s2)
        assert h2 != h1
        assert repo.contar_snapshots() == 2
        lido = repo.obter_snapshot(h1)
        assert lido is not None
        assert lido.payload["universo"] == "IBOV"
        assert lido.payload["x"] == Decimal("1.5")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO snapshot_analitico "
                "(hash, tipo, schema_version, payload_json, criado_em) "
                "VALUES ('ruim', 'universo', '1', '{invalido', 'x')"
            )
        assert repo.obter_snapshot("ruim") is None

    def test_projecao_preco_ausente_zero_e_float_rejeitado(self, runtime):
        repo = self._repo(runtime)
        self._registrar(repo, _completo("SEM", None))
        self._registrar(repo, _completo("ZERO", Decimal("0")))
        with runtime.manager.connection() as conn:
            linhas = dict(
                conn.execute(
                    "SELECT ticker_observado, preco_referencia "
                    "FROM analise_resultado"
                ).fetchall()
            )
        assert linhas["SEM"] is None
        assert linhas["ZERO"] == 0
        with pytest.raises(PersistenceDecimalError):
            self._registrar(
                repo, replace(_completo("FLOAT"), preco_referencia=1.5)
            )

    def test_validar_por_fingerprint_distingue_estados(self, runtime):
        repo = self._repo(runtime)
        resultado = _completo("TEST3", hash_entradas="fp-1")
        self._registrar(repo, resultado)
        versao = repo.codec.adapter_de(resultado).metadados(resultado).versao_algoritmo
        hit = repo.validar_por_fingerprint(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-1",
        )
        assert hit.estado == CACHE_HIT
        divergente = repo.validar_por_fingerprint(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-2",
        )
        assert divergente.estado == CACHE_FINGERPRINT_DIVERGENTE
        outra_versao = repo.validar_por_fingerprint(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo="outra",
            fingerprint_corrente="fp-1",
        )
        assert outra_versao.estado == CACHE_VERSAO_DIVERGENTE
        outro_perfil = repo.validar_por_fingerprint(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil="outro_perfil",
            versao_algoritmo=versao,
            fingerprint_corrente="fp-1",
        )
        assert outro_perfil.estado == CACHE_PERFIL_DIVERGENTE
        sem_fp = replace(resultado, hash_entradas="")
        self._registrar(repo, sem_fp)
        estado = repo.validar_por_fingerprint(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-1",
        )
        assert estado.estado == CACHE_SEM_FINGERPRINT


class TestReadThroughAnalitico:
    def test_cache_hit_nao_calcula_e_divergencia_preserva_historico(
        self, runtime
    ):
        repo = AnalyticsRepository(runtime.manager, now=lambda: _AGORA)
        codec = repo.codec
        servico = ServicoReadThroughAnalitico(repo, codec)
        r1 = _completo("TEST3", Decimal("10"), hash_entradas="fp-1")
        versao = codec.adapter_de(r1).metadados(r1).versao_algoritmo

        def falha():
            raise AssertionError("não deveria calcular em cache hit")

        repo.anexar(codec.registro_de_resultado(r1, ticker="TEST3"))
        hit = servico.atualizar_em_background(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-1",
            data_referencia=_REF,
            calcular=falha,
        )
        assert hit.acerto_cache is True
        assert hit.estado == CACHE_HIT

        r2 = _completo("TEST3", Decimal("9"), hash_entradas="fp-2")
        mudado = servico.atualizar_em_background(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-2",
            data_referencia=_REF,
            calcular=lambda: r2,
        )
        assert mudado.calculado is True
        assert mudado.estado == CACHE_FINGERPRINT_DIVERGENTE
        assert mudado.registro.fingerprint_entradas == "fp-2"
        assert repo.contar_resultados() == 2
        assert [x.resultado for x in repo.historico("TEST3")] == [r1, r2]

    def test_importado_sem_fingerprint_ultimo_conhecido_nunca_cache_hit(
        self, runtime
    ):
        repo = AnalyticsRepository(runtime.manager, now=lambda: _AGORA)
        codec = repo.codec
        servico = ServicoReadThroughAnalitico(repo, codec)
        importado = _completo("TEST3", Decimal("10"), hash_entradas="")
        repo.anexar(
            codec.registro_de_resultado(
                importado,
                origem=ORIGEM_IMPORTADO,
                ticker="TEST3",
            )
        )
        versao = codec.adapter_de(importado).metadados(importado).versao_algoritmo
        exibido = servico.ler_para_exibicao(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
        )
        assert exibido.resultado == importado
        estado = servico.validar_leitura(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-x",
        )
        assert estado.estado == CACHE_SEM_FINGERPRINT
        novo = _completo("TEST3", Decimal("10"), hash_entradas="fp-x")
        atualizado = servico.atualizar_em_background(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            fingerprint_corrente="fp-x",
            data_referencia=_REF,
            calcular=lambda: novo,
        )
        assert atualizado.calculado is True
        assert atualizado.ultimo_conhecido.resultado == importado
        assert repo.contar_resultados() == 2
        assert repo.obter_corrente(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
        ).resultado == novo

    def test_mudanca_de_versao_e_perfil_invalida_sem_apagar_historico(
        self, runtime
    ):
        repo = AnalyticsRepository(runtime.manager, now=lambda: _AGORA)
        codec = repo.codec
        servico = ServicoReadThroughAnalitico(repo, codec)
        r1 = _completo("TEST3", Decimal("10"), hash_entradas="fp-1")
        versao = codec.adapter_de(r1).metadados(r1).versao_algoritmo
        repo.anexar(codec.registro_de_resultado(r1, ticker="TEST3"))
        nova = _completo("TEST3", Decimal("10"), hash_entradas="fp-1")
        versao_div = servico.atualizar_em_background(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo="outra-versao",
            fingerprint_corrente="fp-1",
            data_referencia=_REF,
            calcular=lambda: nova,
        )
        assert versao_div.estado == CACHE_VERSAO_DIVERGENTE
        assert versao_div.calculado is True
        assert repo.contar_resultados() == 2
        outro = _simples("PERF3", Decimal("5"), hash_entradas="fp-s")
        repo.anexar(codec.registro_de_resultado(outro, ticker="PERF3"))
        versao_s = codec.adapter_de(outro).metadados(outro).versao_algoritmo
        perfil_div = servico.atualizar_em_background(
            "PERF3",
            tipo_analise=TIPO_GB_SIMPLE,
            perfil="outro_perfil",
            versao_algoritmo=versao_s,
            fingerprint_corrente="fp-s",
            data_referencia=_REF,
            calcular=lambda: outro,
        )
        assert perfil_div.estado == CACHE_PERFIL_DIVERGENTE
        assert perfil_div.calculado is True
        assert repo.contar_resultados() == 4
        assert len(repo.historico("PERF3")) == 2
        assert versao is not None

    def test_renderizacao_apenas_le_e_nao_valida_fingerprint(self):
        class StoreLeitura:
            def obter_corrente(self, *args, **kwargs):
                return "registro"

            def validar_por_fingerprint(self, *args, **kwargs):
                raise AssertionError("renderização não deve validar fingerprint")

        servico = ServicoReadThroughAnalitico(StoreLeitura(), object())
        assert servico.ler_para_exibicao(
            "TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo="v",
        ) == "registro"


class TestImportacaoMotores:
    def test_importacao_idempotente_fonte_intacta_e_preservacao(self, ambiente):
        root, paths, runtime = ambiente
        antes = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        relatorios = importar_motores_legado(runtime.manager, paths)
        assert len(relatorios) == 2
        completo = next(
            r for r in relatorios if r.dataset == "fundamental_ratings"
        )
        simples = next(
            r for r in relatorios if r.dataset == "fundamental_ratings_simple"
        )
        assert completo.status == "completed"
        assert completo.records_inserted == 3
        assert completo.linhas_sem_fingerprint == 1
        assert completo.as_dict()["identidade"][
            "instrumento_minimo_criado"
        ] == 2
        assert simples.records_inserted == 1
        assert simples.linhas_sem_fingerprint == 0
        repo = AnalyticsRepository(runtime.manager)
        assert repo.contar_resultados() == 4
        historico = repo.historico(
            "TEST3", tipo_analise=TIPO_GRAHAM_BUFFETT
        )
        assert len(historico) == 2
        assert historico[0].origem == ORIGEM_IMPORTADO
        assert historico[0].fingerprint_entradas == "fp-1"
        assert historico[0].perfil == PERFIL_COMPLETO
        assert historico[0].schema_version == "1"
        assert historico[0].execucao_id == "exec-completo"
        assert historico[0].created_at == _AGORA
        assert historico[0].resultado == _completo(
            "TEST3", Decimal("10"), data=date(2026, 9, 1), hash_entradas="fp-1"
        )
        assert historico[1].fingerprint_entradas is None
        assert historico[1].preco_referencia == Decimal(0)
        simple_hist = repo.historico("TEST3", tipo_analise=TIPO_GB_SIMPLE)
        assert simple_hist[0].resultado == _simples(
            "TEST3", Decimal("5.25"), hash_entradas="fp-s"
        )
        assert simple_hist[0].perfil == PERFIL_SIMPLIFICADO
        with runtime.manager.connection() as conn:
            linhas = dict(
                conn.execute(
                    "SELECT ticker_observado, preco_referencia "
                    "FROM analise_resultado WHERE tipo_analise = "
                    "'graham_buffett'"
                ).fetchall()
            )
        assert linhas["TEST3"] == 0
        assert linhas["VALE3"] is None
        repetido = importar_motores_legado(runtime.manager, paths)
        completo_rep = next(
            r for r in repetido if r.dataset == "fundamental_ratings"
        )
        assert completo_rep.records_inserted == 0
        assert completo_rep.records_ignored == 3
        assert repo.contar_resultados() == 4
        depois = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        assert depois == antes

    def test_identidade_i1_ativa_historica_e_minima(self, tmp_path: Path):
        (tmp_path / "fundamental-ratings").mkdir()
        for ticker in ("PETR4", "VALE3", "NOVO3"):
            (tmp_path / "fundamental-ratings" / f"{ticker}.jsonl").write_text(
                serializar_resultado(
                    _completo(ticker, Decimal("10"), hash_entradas="fp")
                )
                + "\n",
                encoding="utf-8",
            )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x','x')"
            )
            ativo_id = conn.execute("SELECT id FROM instrumento").fetchone()[0]
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                "VALUES (?, 'ticker', 'PETR4', 'B3', 'x', 'x')",
                (ativo_id,),
            )
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x','x')"
            )
            historico_id = conn.execute(
                "SELECT id FROM instrumento ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, "
                "vigente_desde, vigente_ate, criado_em) "
                "VALUES (?, 'ticker', 'VALE3', 'B3', 'x', 'x', 'y', 'x')",
                (historico_id,),
            )
        relatorio = importar_motores_legado(
            runtime.manager, paths, batch_size=1
        )[0]
        assert relatorio.as_dict()["identidade"] == {
            "alias_ativo": 1,
            "alias_historico": 1,
            "instrumento_minimo_criado": 1,
        }
        repo = AnalyticsRepository(runtime.manager)
        assert repo.identificar("VALE3") == historico_id
        with runtime.manager.connection() as conn:
            aliases_novo = conn.execute(
                "SELECT a.tipo, a.valor, a.fonte FROM instrumento_alias a "
                "JOIN analise_resultado r ON r.instrumento_id = a.instrumento_id "
                "WHERE r.ticker_observado = 'NOVO3'"
            ).fetchall()
        assert [tuple(item) for item in aliases_novo] == [
            ("ticker", "NOVO3", FONTE_ALIAS_MOTORES_ANALITICOS)
        ]

    def test_inconsistentes_retomada_e_linhas_corrompidas(self, tmp_path: Path):
        base = tmp_path / "fundamental-ratings"
        base.mkdir()
        (base / "AAA1.jsonl").write_text("{invalido\n", encoding="utf-8")
        for ticker in ("BBB1", "CCC1"):
            (base / f"{ticker}.jsonl").write_text(
                serializar_resultado(_completo(ticker, hash_entradas="fp"))
                + "\n",
                encoding="utf-8",
            )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = AnalyticsRepository(runtime.manager)
        original = repo.anexar_registro_em
        chamadas = {"n": 0}

        def falhar_na_segunda(conn, registro, *, instrumento_id):
            chamadas["n"] += 1
            if chamadas["n"] == 2:
                raise RuntimeError("falha de lote simulada")
            return original(conn, registro, instrumento_id=instrumento_id)

        repo.anexar_registro_em = falhar_na_segunda  # type: ignore[method-assign]
        importer = AnalyticsLegacyImporter(runtime.manager, paths, repo)
        with pytest.raises(Exception):
            importer.importar(batch_size=1)
        assert repo.contar_resultados() == 1
        with runtime.manager.connection() as conn:
            execucao = conn.execute(
                "SELECT status, checkpoint, records_inconsistent "
                "FROM import_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert execucao[0] == "failed"
        assert execucao[1] is not None
        assert execucao[2] == 1
        repo.anexar_registro_em = original  # type: ignore[method-assign]
        relatorio = importer.importar(batch_size=1)[0]
        assert relatorio.records_inserted == 1
        assert relatorio.records_inconsistent == 0
        assert repo.contar_resultados() == 2

    def test_registros_leem_linhas_validas_e_invalidas(self, ambiente):
        root, paths, _ = ambiente
        registros = registros_motores_analiticos(
            paths,
            root / "fundamental-ratings" / "TEST3.jsonl",
            TIPO_GRAHAM_BUFFETT,
        )
        assert len(registros) == 2
        assert [r.natural_key for r in registros] == [
            "TEST3|1",
            "TEST3|2",
        ]
        assert all(r.is_valid for r in registros)


class TestEquivalenciaCutoverMotores:
    def test_validacao_reprova_divergencia_e_bloqueia_cutover(self, ambiente):
        _, paths, runtime = ambiente
        repo = AnalyticsRepository(runtime.manager)
        importar_motores_legado(runtime.manager, paths)
        instrumento_id = repo.identificar("TEST3")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO analise_resultado ("
                "instrumento_id, ticker_observado, tipo_analise, perfil, "
                "versao_algoritmo, data_referencia, fingerprint_entradas, "
                "status, schema_version, origem, preco_referencia, payload_json, "
                "executado_em, created_at, snapshot_hash"
                ") VALUES (?, 'TEST3', 'graham_buffett', 'gb_complete_v1', "
                "'v', '2026-09-04', 'fp-extra', 'available', '1', 'importado', "
                "NULL, '{}', NULL, 'x', NULL)",
                (instrumento_id,),
            )
        relatorio = AnalyticsEquivalenceValidator(repo, paths).validar()
        assert relatorio.passed is False
        nomes = {
            check.name for check in relatorio.checks if not check.passed
        }
        assert "motores_contagem" in nomes
        servico = MotoresAnaliticosMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        resultado = MigrarMotoresAnaliticosUseCase(servico).executar()
        assert resultado.sucesso is False
        assert servico.active_source() == "legacy"

    def test_checks_especificos_reprovam_divergencia(self, tmp_path: Path):
        base = tmp_path / "fundamental-ratings"
        base.mkdir()
        original = _completo("TEST3", Decimal("10"), hash_entradas="fp-1")
        (base / "TEST3.jsonl").write_text(
            serializar_resultado(original) + "\n", encoding="utf-8"
        )
        paths = DataPaths.for_injected_cache(tmp_path)
        codec = AnalyticsCodec()
        esperado = codec.registro_de_resultado(original, ticker="TEST3")
        divergente = _completo("TEST3", Decimal("9"), hash_entradas="fp-2")
        linha = LinhaAnalitica(
            id=1,
            instrumento_id=1,
            ticker_observado="TEST3",
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil="outro_perfil",
            versao_algoritmo="outra_versao",
            data_referencia=_REF.isoformat(),
            fingerprint_entradas="fp-diferente",
            status="available",
            schema_version="1",
            origem="importado",
            preco_referencia=codec.codificar_preco(Decimal("9")),
            payload_json=serializar_resultado(divergente),
            executado_em=None,
            created_at=_AGORA.isoformat(),
            snapshot_hash=None,
        )

        class FakeRepo:
            def __init__(self) -> None:
                self.codec = codec

            def listar_linhas(self):
                return [linha]

            def identificar(self, ticker):
                return 1 if ticker == "TEST3" else None

        relatorio = AnalyticsEquivalenceValidator(FakeRepo(), paths).validar()
        falhas = {
            check.name for check in relatorio.checks if not check.passed
        }
        assert {
            "motores_perfis_versoes",
            "motores_fingerprints",
            "motores_payload",
            "motores_ausencia_zero",
        } <= falhas
        assert "motores_contagem" not in falhas
        assert "motores_instrumentos" not in falhas
        assert esperado.fingerprint_entradas == "fp-1"

    def test_cutover_completo_reexecucao_backup_e_rollback(self, ambiente):
        _, paths, runtime = ambiente
        repo = AnalyticsRepository(runtime.manager)
        servico = MotoresAnaliticosMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        caso = MigrarMotoresAnaliticosUseCase(servico)
        resultado = caso.executar()
        assert resultado.sucesso is True
        assert resultado.dominio == DOMINIO_MOTORES_ANALITICOS
        assert servico.active_source() == "sqlite"
        assert resultado.backup_path is not None
        assert Path(resultado.backup_path).exists()
        assert resultado.validacao.passed is True
        assert len(resultado.importacoes) == 2
        assert repo.contar_resultados() == 4
        repetido = caso.executar()
        assert repetido.sucesso is True
        assert repetido.reexecucao is True
        assert repetido.importacoes == ()
        assert repo.contar_resultados() == 4
        rollback = caso.executar(rollback=True)
        assert rollback.sucesso is True
        assert servico.active_source() == "legacy"
        assert repo.contar_resultados() == 4

    def test_arranque_nao_importa_nem_altera_cutover(self, tmp_path: Path):
        _seed_motores(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = AnalyticsRepository(runtime.manager)
        servico = MotoresAnaliticosMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        assert repo.contar_resultados() == 0
        assert servico.active_source() == "legacy"

    def test_gate_antes_e_depois_sem_dual_write(self, tmp_path: Path):
        class Gate:
            def __init__(self):
                self.fonte = "legacy"

            def active_source(self, domain):
                assert domain == DOMINIO_MOTORES_ANALITICOS
                return self.fonte

        gate = Gate()
        legacy_completo = JsonFundamentalRatingStore(tmp_path)
        legacy_simples = JsonFundamentalSimplificadoStore(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = AnalyticsRepository(runtime.manager, now=lambda: _AGORA)
        completo = GatedFundamentalRatingStore(
            gate=gate,
            legacy=legacy_completo,
            sqlite=ResultadoCompletoSQLiteStore(repo),
        )
        simples = GatedFundamentalSimplificadoStore(
            gate=gate,
            legacy=legacy_simples,
            sqlite=ResultadoSimplificadoSQLiteStore(repo),
        )
        r1 = _completo("TEST3")
        s1 = _simples("TEST3")
        completo.registrar(r1)
        simples.registrar(s1)
        assert legacy_completo.obter("TEST3") == r1
        assert legacy_simples.obter("TEST3") == s1
        assert repo.contar_resultados() == 0
        gate.fonte = "sqlite"
        caminho = tmp_path / "fundamental-ratings" / "TEST3.jsonl"
        antes = caminho.read_bytes()
        r2 = _completo("TEST3", Decimal("9"))
        s2 = _simples("TEST3", Decimal("8"))
        completo.registrar(r2)
        simples.registrar(s2)
        assert completo.obter("TEST3") == r2
        assert simples.obter("TEST3") == s2
        assert repo.contar_resultados() == 2
        assert caminho.read_bytes() == antes

    def test_composicao_gateada_preserva_consumidores_antes_e_depois(
        self, tmp_path: Path
    ):
        _seed_motores(tmp_path)
        nucleo = montar_nucleo(CacheManager(cache_dir=tmp_path))
        assert (
            nucleo.motores_analiticos_migration.active_source() == "legacy"
        )
        assert nucleo.analytics_repository.contar_resultados() == 0
        legado = nucleo.fundamental_rating_store.obter("TEST3")
        assert legado is not None
        assert legado.preco_referencia == Decimal("0")
        assert nucleo.motores_analiticos_migration.importar_legado()
        assert (
            nucleo.motores_analiticos_migration.validar_equivalencia().passed
        )
        assert (
            nucleo.motores_analiticos_migration.executar_cutover()[
                "active_source"
            ]
            == "sqlite"
        )
        historico = nucleo.fundamental_rating_store.historico("TEST3")
        assert len(historico) == 2
        assert historico[0].preco_referencia == Decimal("10")
        assert historico[1].preco_referencia == Decimal(0)
        assert nucleo.fundamental_rating_store.obter("TEST3") == historico[-1]
        legado_antes = (
            tmp_path / "fundamental-ratings" / "TEST3.jsonl"
        ).read_bytes()
        nucleo.fundamental_rating_store.registrar(
            _completo("TEST3", Decimal("7"), hash_entradas="fp-novo")
        )
        assert (
            tmp_path / "fundamental-ratings" / "TEST3.jsonl"
        ).read_bytes() == legado_antes
        assert nucleo.analytics_repository.contar_resultados() == 5
        provider = ProvedorPerfisFundamental(
            simplificado_store=nucleo.fundamental_simplificado_rating_store,
            completo_store=nucleo.fundamental_rating_store,
            perfil_padrao="gb_complete_v1",
        )
        assert provider.obter_perfil(
            "TEST3", "gb_complete_v1"
        ).preco_referencia == Decimal("7")
        assert nucleo.fundamental_rating_store.obter(
            "TEST3"
        ) == provider.obter_perfil("TEST3", "gb_complete_v1")
        assert nucleo.fundamental_simplificado_rating_store.obter(
            "TEST3"
        ).preco_referencia == Decimal("5.25")
        (tmp_path / "fundamental-ratings" / "TEST3.jsonl").write_text(
            "{corrompido", encoding="utf-8"
        )
        assert nucleo.fundamental_rating_store.obter(
            "TEST3"
        ).preco_referencia == Decimal("7")
        assert provider.historico_perfil("TEST3", "gb_complete_v1")


class TestReadModelConsumidores:
    def test_read_model_apenas_le_sem_validar_fingerprint(self):
        class Store:
            def __init__(self):
                self.chamadas = []

            def obter(self, ticker, data=None):
                self.chamadas.append(("obter", ticker, data))
                return f"res-{ticker}"

            def historico(self, ticker):
                self.chamadas.append(("historico", ticker))
                return [f"h-{ticker}"]

            def validar_por_fingerprint(self, *args, **kwargs):
                raise AssertionError("não pode validar fingerprint na leitura")

            def calcular(self, *args, **kwargs):
                raise AssertionError("não pode calcular na renderização")

        store = Store()
        assert ler_resultado_persistido(store, "TEST3") == "res-TEST3"
        assert ler_historico_persistido(store, "TEST3") == ["h-TEST3"]
        assert listar_resultados_persistidos(store, ["TEST3", "VALE3"]) == {
            "TEST3": "res-TEST3",
            "VALE3": "res-VALE3",
        }
        assert all(
            chamada[0] in {"obter", "historico"}
            for chamada in store.chamadas
        )
        provider = ProvedorPerfisFundamental(
            simplificado_store=store,
            completo_store=store,
            perfil_padrao="gb_simple_v1",
        )
        assert provider.obter_perfil("TEST3", "gb_simple_v1") == "res-TEST3"
        assert provider.historico_perfil("TEST3", "gb_simple_v1") == ["h-TEST3"]
        resultado, historico = ler_avaliacao_perfil(
            provider, "TEST3", "gb_simple_v1"
        )
        assert resultado == "res-TEST3"
        assert historico == ["h-TEST3"]
        assert all(
            chamada[0] in {"obter", "historico"}
            for chamada in store.chamadas
        )

    def test_job_evolucao_apenas_le_sem_validar_fingerprint(self):
        class Store:
            def datas(self, ticker):
                return [date(2026, 9, 4)]

            def historico(self, ticker, inicio, fim):
                return []

            def validar_por_fingerprint(self, *args, **kwargs):
                raise AssertionError("não pode validar fingerprint")

            def calcular(self, *args, **kwargs):
                raise AssertionError("não pode calcular na renderização")

        series = evolucao_job.preparar_series(
            Store(), "TEST3", ancora=date(2026, 9, 4)
        )
        assert len(series) == 8
        assert all(serie.vazia for serie in series)

    def test_read_model_evolucao_le_datas_e_observacoes(self):
        class StoreHistorico:
            def datas(self, ticker):
                return [date(2026, 9, 1), date(2026, 9, 4)]

            def historico(self, ticker, inicio, fim):
                assert ticker == "TEST3"
                assert inicio <= fim
                return ["obs"]

            def validar_por_fingerprint(self, *args, **kwargs):
                raise AssertionError("não pode validar fingerprint")

        leitura = ReadModelEvolucao(StoreHistorico())
        assert leitura.datas("TEST3") == [
            date(2026, 9, 1),
            date(2026, 9, 4),
        ]
        assert leitura.observacoes(
            "TEST3", date(2026, 9, 1), date(2026, 9, 4)
        ) == ["obs"]


class TestDocumentacaoChangesReconciliadas:
    def test_changes_ativas_nao_citam_stores_json_ou_jsonl_de_resultados(self):
        proibidos = (
            "JSONL",
            "technical-analysis",
            "fundamental-universes-relative",
        )
        for change in (
            "analise-tecnica-ativos",
            "avaliacao-fundamentalista-relativa",
        ):
            base = _ROOT / "openspec" / "changes" / change
            conteudo = "\n".join(
                path.read_text(encoding="utf-8")
                for path in sorted(base.rglob("*.md"))
            )
            for termo in proibidos:
                assert termo not in conteudo, f"{change} ainda cita {termo}"
            assert "persistencia-motores-analiticos" in conteudo
            assert "analise_resultado" in conteudo


class TestCLIPersistenciaMotores:
    def test_parser_registra_subcomando(self):
        args = argparse.Namespace(
            comando="persistencia",
            operacao="migrar-motores-analiticos",
            pretty=True,
        )
        from flowscope.presentation.cli import build_parser

        parsed = build_parser().parse_args(
            ["persistencia", "migrar-motores-analiticos", "--pretty"]
        )
        assert parsed.operacao == args.operacao == "migrar-motores-analiticos"
        assert parsed.pretty is True

    def test_cli_sucesso_reexecucao_falha_e_relatorio(
        self, ambiente, monkeypatch, capsys
    ):
        _, paths, runtime = ambiente
        servico = MotoresAnaliticosMigrationService(
            runtime.manager, paths, runtime.backup
        )
        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: servico,
        )
        args = argparse.Namespace(
            comando="persistencia",
            operacao="migrar-motores-analiticos",
            pretty=False,
        )
        cli_persistencia.executar_persistencia(args)
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert payload["dominio"] == DOMINIO_MOTORES_ANALITICOS
        assert payload["estado"] == "sqlite"
        assert payload["backup_path"]
        assert len(payload["importacoes"]) == 2
        cli_persistencia.executar_persistencia(args)
        repetido = json.loads(capsys.readouterr().out)
        assert repetido["reexecucao"] is True
        assert repetido["importacoes"] == []

    def test_cli_falha_nao_ativa_sqlite(
        self, tmp_path: Path, monkeypatch, capsys
    ):
        _seed_motores(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = AnalyticsRepository(runtime.manager)
        importar_motores_legado(runtime.manager, paths)
        instrumento_id = repo.identificar("TEST3")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO analise_resultado ("
                "instrumento_id, ticker_observado, tipo_analise, perfil, "
                "versao_algoritmo, data_referencia, fingerprint_entradas, "
                "status, schema_version, origem, preco_referencia, payload_json, "
                "executado_em, created_at, snapshot_hash"
                ") VALUES (?, 'TEST3', 'graham_buffett', 'gb_complete_v1', "
                "'v', '2026-09-04', 'x', 'available', '1', 'importado', NULL, "
                "'{}', NULL, 'x', NULL)",
                (instrumento_id,),
            )
        servico = MotoresAnaliticosMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: servico,
        )
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(
                argparse.Namespace(
                    comando="persistencia",
                    operacao="migrar-motores-analiticos",
                    pretty=False,
                )
            )
        assert exc.value.code == 1
        saida = capsys.readouterr()
        payload = json.loads(saida.out)
        assert payload["sucesso"] is False
        assert payload["estado"] == "legacy"
        assert servico.active_source() == "legacy"
        assert "Erro (migracao_motores_analiticos)" in saida.err
