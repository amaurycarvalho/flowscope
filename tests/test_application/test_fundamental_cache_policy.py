"""Testes da política pura de cache de fundamentos."""

import os
import time
from datetime import UTC, date, datetime, timedelta, timezone

from flowscope.application.fundamental_aquisicao import (
    CategoriaFalha,
    DesfechoAquisicao,
    FalhaFonte,
)
from flowscope.application.fundamental_cache_policy import (
    TTL_SEGURANCA_FUNDAMENTOS,
    AcaoCacheFundamental,
    EstadoCacheObservacao,
    cache_valido,
    decidir_cache_fundamental,
    dentro_do_ttl,
    hoje_local,
    normalizar_instante,
)

HOJE = date(2026, 9, 15)
AGORA = datetime(2026, 9, 15, 12, 0, tzinfo=UTC)
COMPLETA = EstadoCacheObservacao(
    existe=True,
    completa=True,
    schema_atual=True,
    fetched_at=AGORA - timedelta(hours=1),
)
TOTAL_CONEXAO = DesfechoAquisicao.falha(
    "FUNDAMENTUS", CategoriaFalha.CONEXAO
)


def _decidir(**kwargs):
    base = {
        "data_pedida": HOJE - timedelta(days=1),
        "hoje": HOJE,
        "agora": AGORA,
    }
    base.update(kwargs)
    return decidir_cache_fundamental(**base)


class TestDataLocalEInstantes:
    def test_hoje_local_usa_data_local_do_processo(self, monkeypatch):
        if not hasattr(time, "tzset"):
            return
        anterior = os.environ.get("TZ")
        monkeypatch.setenv("TZ", "America/Sao_Paulo")
        time.tzset()
        try:
            agora = datetime(2026, 9, 15, 1, 0, tzinfo=UTC)
            assert hoje_local(agora) == date(2026, 9, 14)
        finally:
            if anterior is None:
                monkeypatch.delenv("TZ", raising=False)
            else:
                monkeypatch.setenv("TZ", anterior)
            time.tzset()

    def test_hoje_local_sem_instante_usa_relogio_local(self):
        assert hoje_local() == datetime.now().astimezone().date()

    def test_normalizar_instante_tolera_ausente_invalido_e_naive(self):
        assert normalizar_instante(None) is None
        assert normalizar_instante("nao-e-data") is None
        assert normalizar_instante(123) is None  # type: ignore[arg-type]
        assert normalizar_instante("2026-09-15T10:00:00") == datetime(
            2026, 9, 15, 10, 0, tzinfo=UTC
        )
        assert normalizar_instante(
            datetime(2026, 9, 15, 10, 0, tzinfo=timezone(timedelta(hours=-3)))
        ) == datetime(2026, 9, 15, 13, 0, tzinfo=UTC)


class TestCriterioCacheValido:
    def test_completa_atual_dentro_da_retencao_e_nao_futura(self):
        assert cache_valido(HOJE, HOJE, COMPLETA)
        assert cache_valido(
            HOJE - timedelta(days=365), HOJE, COMPLETA
        )
        assert not cache_valido(
            HOJE - timedelta(days=366), HOJE, COMPLETA
        )
        assert not cache_valido(AGORA.date() + timedelta(days=1), HOJE, COMPLETA)
        assert not cache_valido(HOJE, HOJE, None)
        assert not cache_valido(
            HOJE,
            HOJE,
            EstadoCacheObservacao(existe=True, completa=False, schema_atual=True),
        )
        assert not cache_valido(
            HOJE,
            HOJE,
            EstadoCacheObservacao(existe=True, completa=True, schema_atual=False),
        )

    def test_ttl_tolera_fetched_at_ausente_ou_invalido_como_expirado(self):
        assert dentro_do_ttl(COMPLETA, AGORA)
        assert dentro_do_ttl(
            EstadoCacheObservacao(
                existe=True,
                completa=True,
                schema_atual=True,
                fetched_at=AGORA - TTL_SEGURANCA_FUNDAMENTOS,
            ),
            AGORA,
        )
        assert not dentro_do_ttl(
            EstadoCacheObservacao(
                existe=True,
                completa=True,
                schema_atual=True,
                fetched_at=AGORA - TTL_SEGURANCA_FUNDAMENTOS - timedelta(seconds=1),
            ),
            AGORA,
        )
        assert not dentro_do_ttl(
            EstadoCacheObservacao(existe=True, completa=True, schema_atual=True),
            AGORA,
        )
        assert not dentro_do_ttl(
            EstadoCacheObservacao(
                existe=True,
                completa=True,
                schema_atual=True,
                fetched_at="invalido",
            ),
            AGORA,
        )

    def test_ttl_compartilhado_com_provider_do_fundamentus(self):
        from flowscope.infrastructure.fii.fundamentus.provider import (
            _SAFETY_TTL,
        )

        assert TTL_SEGURANCA_FUNDAMENTOS == timedelta(hours=24)
        assert _SAFETY_TTL == TTL_SEGURANCA_FUNDAMENTOS


class TestLeituraAntesDaAquisicao:
    def test_passado_com_cache_valido_serve_sem_rede(self):
        decisao = _decidir(observacao=COMPLETA)
        assert decisao.acao is AcaoCacheFundamental.SERVIR_CACHE

    def test_passado_sem_cache_recomputa(self):
        assert _decidir(observacao=None).acao is AcaoCacheFundamental.RECOMPUTAR
        parcial = EstadoCacheObservacao(
            existe=True,
            completa=False,
            schema_atual=True,
            fetched_at=AGORA,
        )
        assert _decidir(observacao=parcial).acao is AcaoCacheFundamental.RECOMPUTAR

    def test_hoje_dentro_do_ttl_serve_cache(self):
        decisao = _decidir(data_pedida=HOJE, observacao=COMPLETA)
        assert decisao.acao is AcaoCacheFundamental.SERVIR_CACHE

    def test_hoje_apos_ttl_recomputa(self):
        expirada = EstadoCacheObservacao(
            existe=True,
            completa=True,
            schema_atual=True,
            fetched_at=AGORA - timedelta(hours=24, seconds=1),
        )
        decisao = _decidir(data_pedida=HOJE, observacao=expirada)
        assert decisao.acao is AcaoCacheFundamental.RECOMPUTAR

    def test_hoje_sem_fetched_at_recomputa(self):
        sem_instante = EstadoCacheObservacao(
            existe=True, completa=True, schema_atual=True
        )
        decisao = _decidir(data_pedida=HOJE, observacao=sem_instante)
        assert decisao.acao is AcaoCacheFundamental.RECOMPUTAR

    def test_force_refresh_ignora_cache(self):
        decisao = _decidir(
            observacao=COMPLETA, force_refresh=True
        )
        assert decisao.acao is AcaoCacheFundamental.RECOMPUTAR

    def test_data_futura_nao_usa_cache(self):
        decisao = _decidir(
            data_pedida=HOJE + timedelta(days=1), observacao=COMPLETA
        )
        assert decisao.acao is AcaoCacheFundamental.RECOMPUTAR


class TestAposAquisicao:
    def test_sucesso_usa_resultado_e_substitui_hoje_completo(self):
        decisao = _decidir(
            data_pedida=HOJE,
            observacao=COMPLETA,
            aquisicao=DesfechoAquisicao(
                fontes_tentadas=("FUNDAMENTUS",),
                contribuicao_utilizavel=True,
            ),
        )
        assert decisao.acao is AcaoCacheFundamental.USAR_RESULTADO
        assert decisao.substituir_observacao_existente is True

    def test_sucesso_em_passado_nao_forca_substituicao(self):
        decisao = _decidir(
            observacao=COMPLETA,
            aquisicao=DesfechoAquisicao(
                fontes_tentadas=("FUNDAMENTUS",),
                contribuicao_utilizavel=True,
            ),
        )
        assert decisao.acao is AcaoCacheFundamental.USAR_RESULTADO
        assert decisao.substituir_observacao_existente is False

    def test_contribuicao_parcial_nao_sugere(self):
        desfecho = DesfechoAquisicao(
            fontes_tentadas=("FUNDAMENTUS", "B3"),
            falhas=(FalhaFonte("FUNDAMENTUS", CategoriaFalha.CONEXAO),),
            contribuicao_utilizavel=True,
        )
        decisao = _decidir(
            aquisicao=desfecho,
            datas_validas=[HOJE - timedelta(days=1)],
        )
        assert decisao.acao is AcaoCacheFundamental.USAR_RESULTADO
        assert decisao.data_sugerida is None

    def test_falha_nao_conexao_nao_sugere(self):
        desfecho = DesfechoAquisicao.falha(
            "FUNDAMENTUS", CategoriaFalha.TICKER_INEXISTENTE
        )
        decisao = _decidir(
            aquisicao=desfecho,
            datas_validas=[HOJE - timedelta(days=1)],
        )
        assert decisao.acao is AcaoCacheFundamental.USAR_RESULTADO
        assert decisao.data_sugerida is None

    def test_causas_mistas_nao_sugerem(self):
        desfecho = DesfechoAquisicao(
            fontes_tentadas=("FUNDAMENTUS", "CVM"),
            falhas=(
                FalhaFonte("FUNDAMENTUS", CategoriaFalha.CONEXAO),
                FalhaFonte("CVM", CategoriaFalha.LAYOUT),
            ),
        )
        decisao = _decidir(
            aquisicao=desfecho,
            datas_validas=[HOJE - timedelta(days=1)],
        )
        assert decisao.acao is AcaoCacheFundamental.USAR_RESULTADO
        assert decisao.data_sugerida is None

    def test_hoje_apos_ttl_com_cache_em_falha_de_conexao_serve_stale(self):
        expirada = EstadoCacheObservacao(
            existe=True,
            completa=True,
            schema_atual=True,
            fetched_at=AGORA - timedelta(hours=25),
        )
        decisao = _decidir(
            data_pedida=HOJE,
            observacao=expirada,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[HOJE - timedelta(days=1)],
        )
        assert decisao.acao is AcaoCacheFundamental.SERVIR_CACHE_STALE_COM_AVISO

    def test_hoje_sem_cache_sugere_data_valida_mais_recente_anterior(self):
        decisao = _decidir(
            data_pedida=HOJE,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[
                HOJE - timedelta(days=5),
                HOJE - timedelta(days=1),
                HOJE - timedelta(days=2),
                HOJE,
            ],
        )
        assert decisao.acao is AcaoCacheFundamental.SUGERIR_DATA
        assert decisao.data_sugerida == HOJE - timedelta(days=1)

    def test_passado_sugere_mais_proxima_por_distancia_absoluta(self):
        pedida = date(2026, 9, 10)
        decisao = _decidir(
            data_pedida=pedida,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[
                date(2026, 9, 6),
                date(2026, 9, 13),
                date(2026, 9, 15),
            ],
        )
        assert decisao.data_sugerida == date(2026, 9, 13)

    def test_passado_desempata_para_a_data_mais_antiga(self):
        pedida = date(2026, 9, 10)
        decisao = _decidir(
            data_pedida=pedida,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[date(2026, 9, 8), date(2026, 9, 12)],
        )
        assert decisao.data_sugerida == date(2026, 9, 8)

    def test_sugestao_nunca_posterior_a_hoje(self):
        pedida = date(2026, 9, 10)
        decisao = _decidir(
            data_pedida=pedida,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[
                date(2026, 9, 8),
                date(2026, 9, 16),
            ],
        )
        assert decisao.data_sugerida == date(2026, 9, 8)

    def test_sugestao_ignora_fora_da_retencao(self):
        pedida = date(2026, 1, 1)
        decisao = _decidir(
            data_pedida=pedida,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[
                pedida - timedelta(days=400),
                date(2026, 9, 10),
            ],
        )
        assert decisao.data_sugerida == date(2026, 9, 10)

    def test_sem_candidato_retorna_erro_de_conexao(self):
        decisao = _decidir(
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[HOJE + timedelta(days=1)],
        )
        assert decisao.acao is AcaoCacheFundamental.ERRO_CONEXAO
        assert decisao.data_sugerida is None

    def test_hoje_com_cache_parcial_nao_serve_stale(self):
        parcial = EstadoCacheObservacao(
            existe=True,
            completa=False,
            schema_atual=True,
            fetched_at=AGORA - timedelta(hours=25),
        )
        decisao = _decidir(
            data_pedida=HOJE,
            observacao=parcial,
            aquisicao=TOTAL_CONEXAO,
            datas_validas=[HOJE - timedelta(days=2)],
        )
        assert decisao.acao is AcaoCacheFundamental.SUGERIR_DATA
        assert decisao.data_sugerida == HOJE - timedelta(days=2)
