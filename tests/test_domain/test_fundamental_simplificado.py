"""Testes obrigatórios do motor Graham/Buffett Simplificados."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal

from flowscope.domain.fundamental_simplificado import (
    CONFIANCA_ALTA,
    CONFIANCA_BAIXA,
    CONFIANCA_INSUFICIENTE,
    CONFIANCA_MEDIA,
    AvaliacaoSimplificada,
    DadosSimplificado,
    EstadoCriterio,
    Filosofia,
    Recomendacao,
    avaliar_simplificado,
    definicoes_buffett_acoes,
    definicoes_fii_tijolo,
    definicoes_graham_acoes,
    pesos_somam_cem,
)
from flowscope.domain.fundamental_simplificado.aggregation import (
    calcular_cobertura,
)
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.decision import (
    aplicar_tetos_confianca,
    classificar_confianca_base,
)
from flowscope.domain.fundamental_simplificado.models import (
    Dimensao,
    DimensaoResultadoSimplificada,
)

REF = date(2026, 12, 19)
AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _acao(**kwargs: object) -> DadosSimplificado:
    base = dict(
        ticker="TEST3",
        classe="ACAO",
        subtipo="ordinaria",
        setor="Comércio",
        data_referencia=REF,
        preco=Decimal("5"),
        pl=Decimal("5"),
        pvp=Decimal("0.5"),
        dy=Decimal("0.06"),
        lpa=Decimal("1"),
        vpa=Decimal("10"),
        roe=Decimal("0.15"),
        roic=Decimal("0.15"),
        liquidez_corrente=Decimal("2"),
        div_liquida_pl=Decimal("0.3"),
        div_liquida_ebitda=Decimal("1"),
        margem_operacional=Decimal("0.15"),
        margem_liquida=Decimal("0.10"),
        ebit=Decimal("200"),
        receita=Decimal("1000"),
        lucro_liquido=Decimal("1000"),
        valor_mercado=Decimal("1000000000"),
        volume_medio=Decimal("5000000"),
        patrimonio=Decimal("1000"),
        cotas=Decimal("100"),
        dividendos_12m=Decimal("100"),
        fontes=("TESTE",),
    )
    base.update(kwargs)
    return DadosSimplificado(**base)


def _fii_tijolo(**kwargs: object) -> DadosSimplificado:
    base = dict(
        ticker="HGBS11",
        classe="FII",
        subtipo="tijolo",
        data_referencia=REF,
        preco=Decimal("10"),
        pvp=Decimal("1"),
        vpa=Decimal("10"),
        patrimonio=Decimal("1000"),
        cotas=Decimal("100"),
        valor_mercado=Decimal("1000000000"),
        volume_medio=Decimal("5000000"),
        ffo_12m=Decimal("100"),
        dividendos_12m=Decimal("70"),
        ffo_receita_12m=Decimal("0.8"),
        cap_rate=Decimal("0.08"),
        vacancia_media=Decimal("0.02"),
        qtd_imoveis=10,
        nav_ajustado=Decimal("15"),
        p_ffo=Decimal("8"),
        dy=Decimal("0.06"),
        fontes=("TESTE",),
    )
    base.update(kwargs)
    return DadosSimplificado(**base)


def _avaliar(dados: DadosSimplificado) -> AvaliacaoSimplificada:
    return avaliar_simplificado(dados, data_avaliacao=AGORA)


class TestPerfilECriterios:
    def test_pesos_somam_cem_por_dimensao(self):
        assert pesos_somam_cem(definicoes_graham_acoes())
        assert pesos_somam_cem(definicoes_buffett_acoes())
        assert pesos_somam_cem(definicoes_fii_tijolo(Filosofia.GRAHAM))
        assert pesos_somam_cem(definicoes_fii_tijolo(Filosofia.BUFFETT))

    def test_perfil_versionado_e_fingerprint_muda_com_parametro(self):
        outro = ParametrosSimplificados(perfil="gb_simple_v2")
        assert ParametrosSimplificados().fingerprint() != outro.fingerprint()
        assert outro.perfil == "gb_simple_v2"

    def test_dado_ausente_nao_vira_zero_e_reduz_cobertura(self):
        dados = _acao(liquidez_corrente=None)
        resultado = _avaliar(dados)
        qualidade = resultado.resultado_graham.qualidade
        assert qualidade is not None
        criterio = next(
            c for c in qualidade.criterios if c.id == "gbs_g_liquidez_corrente"
        )
        assert criterio.estado is EstadoCriterio.SEM_DADOS
        assert criterio.escore is None
        assert qualidade.cobertura < Decimal(1)

    def test_nao_aplicavel_fica_fora_do_denominador(self):
        from flowscope.domain.fundamental_simplificado.criteria_acoes import (
            criterios_financeira_inconclusiva,
        )

        criterios = criterios_financeira_inconclusiva(
            _acao(setor="Bancos"), Filosofia.GRAHAM
        )
        nao_aplicavel = next(
            c for c in criterios if c.estado is EstadoCriterio.NAO_APLICAVEL
        )
        assert nao_aplicavel.estado is EstadoCriterio.NAO_APLICAVEL
        assert nao_aplicavel.peso > 0
        assert calcular_cobertura(criterios) == Decimal(0)

    def test_menos_de_dois_criterios_nao_pontua(self):
        dados = _acao(
            liquidez_corrente=None,
            div_liquida_pl=None,
            div_bruta_pl=None,
            roe=None,
            roic=None,
            margem_operacional=None,
            margem_liquida=None,
            valor_mercado=None,
            volume_medio=None,
            ebit=None,
            lucro_liquido=None,
        )
        qualidade = _avaliar(dados).resultado_graham.qualidade
        assert qualidade is not None
        assert not qualidade.conclusiva
        assert qualidade.pontuacao is None

    def test_pl_negativo_e_reprovado_nao_barato(self):
        resultado = _avaliar(_acao(pl=Decimal("-2")))
        criterio = next(
            c
            for c in resultado.resultado_graham.preco.criterios
            if c.id == "gbs_g_pl"
        )
        assert criterio.estado is EstadoCriterio.REPROVADO
        assert criterio.escore == Decimal(0)

    def test_lpa_ou_vpa_negativo_reprova_margem_e_proxy(self):
        resultado = _avaliar(_acao(lpa=Decimal("-1")))
        ids = {
            c.id: c
            for d in resultado.resultado_graham.dimensoes
            for c in d.criterios
        }
        assert ids["gbs_g_margem_graham"].estado is EstadoCriterio.REPROVADO
        buffett_ids = {
            c.id: c
            for d in resultado.resultado_buffett.dimensoes
            for c in d.criterios
        }
        assert buffett_ids["gbs_b_valor_estimado"].estado is EstadoCriterio.REPROVADO
        vpa_negativo = _avaliar(_acao(vpa=Decimal("-1")))
        ids_vpa = {
            c.id: c
            for d in vpa_negativo.resultado_graham.dimensoes
            for c in d.criterios
        }
        assert ids_vpa["gbs_g_margem_graham"].estado is EstadoCriterio.REPROVADO
        assert ids_vpa["gbs_g_pvp"].estado is EstadoCriterio.REPROVADO

    def test_dy_alto_sem_cobertura_nao_pontua(self):
        resultado = _avaliar(
            _acao(dy=Decimal("0.20"), dividendos_12m=Decimal("9999"))
        )
        criterio = next(
            c
            for c in resultado.resultado_graham.preco.criterios
            if c.id == "gbs_g_dy_coberto"
        )
        assert criterio.estado is EstadoCriterio.REPROVADO

    def test_dividendos_ausentes_ficam_sem_dados(self):
        resultado = _avaliar(_acao(dividendos_12m=None))
        criterio = next(
            c
            for c in resultado.resultado_graham.preco.criterios
            if c.id == "gbs_g_dy_coberto"
        )
        assert criterio.estado is EstadoCriterio.SEM_DADOS


class TestConfiancaEDecisao:
    def test_acao_completa_nao_supera_confianca_media(self):
        resultado = _avaliar(_acao())
        assert resultado.resultado_graham.confianca == CONFIANCA_MEDIA
        assert resultado.resultado_buffett.confianca == CONFIANCA_MEDIA
        assert resultado.resultado_graham.recomendacao in {
            Recomendacao.OPORTUNIDADE,
            Recomendacao.AGUARDAR,
        }
        assert "Excelente" not in resultado.resultado_graham.recomendacao.value

    def test_risco_grave_prevalece_mesmo_com_notas_altas(self):
        resultado = _avaliar(_acao(patrimonio=Decimal("0")))
        for filosofia in (Filosofia.GRAHAM, Filosofia.BUFFETT):
            alvo = resultado.resultado_por_filosofia[filosofia]
            assert alvo.recomendacao is Recomendacao.EVITAR
            assert alvo.bloqueios_confirmados

    def test_endividamento_acima_do_limite_confirma_risco(self):
        resultado = _avaliar(_acao(div_liquida_pl=Decimal("2")))
        assert resultado.resultado_graham.recomendacao is Recomendacao.EVITAR
        assert resultado.resultado_graham.motivo_inconclusivo == ""

    def test_dados_desatualizados_limitam_confianca_a_baixa(self):
        dados = _acao(data_referencia=date(2024, 1, 1))
        resultado = _avaliar(dados)
        alvo = resultado.resultado_graham
        assert alvo.confianca == CONFIANCA_BAIXA
        assert any("validade" in item for item in alvo.limitacoes)

    def test_baixa_confianca_impede_recomendacao_positiva(self):
        dados = _acao(
            roic=None,
            margem_operacional=None,
            margem_liquida=None,
            valor_mercado=None,
            volume_medio=None,
            ebit=None,
            receita=None,
            lucro_liquido=None,
            lpa=None,
            vpa=None,
            dy=None,
            dividendos_12m=None,
        )
        alvo = _avaliar(dados).resultado_graham
        assert alvo.confianca == CONFIANCA_BAIXA
        assert alvo.recomendacao is Recomendacao.INCONCLUSIVO
        assert alvo.motivo_inconclusivo == "dados_insuficientes"

    def test_excelente_exige_confianca_alta_e_sem_pendencia(self):
        dados = _fii_tijolo()
        resultado = _avaliar(dados)
        alvo = resultado.resultado_graham
        assert alvo.qualidade.pontuacao >= Decimal(90)
        assert alvo.preco.pontuacao >= Decimal(90)
        assert alvo.confianca == CONFIANCA_MEDIA
        assert alvo.recomendacao is Recomendacao.OPORTUNIDADE

    def test_erro_de_renormalizacao_nao_eleva_confianca(self):
        dados = _acao(
            liquidez_corrente=None,
            div_liquida_pl=None,
            div_bruta_pl=None,
            roe=None,
            roic=None,
            margem_operacional=None,
            margem_liquida=None,
            ebit=None,
            receita=None,
        )
        alvo = _avaliar(dados).resultado_graham
        assert alvo.qualidade is not None
        assert alvo.qualidade.cobertura < Decimal("0.8")
        assert alvo.confianca != CONFIANCA_ALTA

    def test_faixas_de_confianca_nos_limites(self):
        parametros = ParametrosSimplificados()
        for cobertura, esperado in (
            (Decimal("0.80"), CONFIANCA_ALTA),
            (Decimal("0.79"), CONFIANCA_MEDIA),
            (Decimal("0.60"), CONFIANCA_MEDIA),
            (Decimal("0.59"), CONFIANCA_BAIXA),
            (Decimal("0.40"), CONFIANCA_BAIXA),
            (Decimal("0.39"), CONFIANCA_INSUFICIENTE),
        ):
            dimensao = DimensaoResultadoSimplificada(
                dimensao=Dimensao.QUALIDADE,
                pontuacao=Decimal(80),
                classificacao="Muito bom",
                cobertura=cobertura,
                conclusiva=True,
            )
            assert (
                classificar_confianca_base(
                    dimensao, dimensao, parametros
                )
                == esperado
            )
        assert aplicar_tetos_confianca(
            CONFIANCA_ALTA, (CONFIANCA_MEDIA, CONFIANCA_BAIXA)
        ) == CONFIANCA_BAIXA

    def test_bons_fundamentos_com_preco_caro_aguardam(self):
        resultado = _avaliar(
            _acao(
                preco=Decimal("20"),
                pl=Decimal("20"),
                pvp=Decimal("2"),
            )
        )
        assert resultado.resultado_graham.recomendacao is Recomendacao.AGUARDAR
        assert resultado.resultado_buffett.recomendacao is Recomendacao.AGUARDAR
        assert resultado.resultado_graham.confianca == CONFIANCA_MEDIA

    def test_fundamentos_ruins_com_preco_barato_nao_sao_oportunidade(self):
        resultado = _avaliar(
            _acao(
                roe=Decimal("-0.2"),
                roic=Decimal("-0.1"),
                margem_operacional=Decimal("-0.1"),
                margem_liquida=Decimal("-0.1"),
                div_liquida_pl=Decimal("1"),
                liquidez_corrente=Decimal("0.5"),
            )
        )
        assert resultado.resultado_graham.recomendacao is Recomendacao.EVITAR
        assert resultado.resultado_buffett.recomendacao is Recomendacao.EVITAR

    def test_filosofias_independentes_podem_divergir(self):
        resultado = _avaliar(
            _acao(
                preco=Decimal("2"),
                pl=Decimal("2"),
                pvp=Decimal("0.2"),
                roe=Decimal("0.10"),
                roic=Decimal("0.08"),
                margem_operacional=Decimal("0.05"),
                margem_liquida=Decimal("0.03"),
                div_liquida_pl=Decimal("0.5"),
                liquidez_corrente=Decimal("1"),
                valor_mercado=Decimal("300000000"),
                volume_medio=Decimal("1000000"),
            )
        )
        assert resultado.resultado_graham.recomendacao is Recomendacao.OPORTUNIDADE
        assert resultado.resultado_buffett.recomendacao is Recomendacao.EVITAR


class TestClassesInconclusivas:
    def test_bdr_sem_subjacente_e_inconclusivo_essencial(self):
        resultado = _avaliar(_acao(classe="BDR", ticker="EXXO34"))
        for alvo in (resultado.resultado_graham, resultado.resultado_buffett):
            assert alvo.recomendacao is Recomendacao.INCONCLUSIVO
            assert alvo.motivo_inconclusivo == "dados_essenciais_ausentes"

    def test_banco_e_insurer_sem_indicadores_regulatorios(self):
        banco = _avaliar(_acao(setor="Bancos"))
        for alvo in (banco.resultado_graham, banco.resultado_buffett):
            assert alvo.recomendacao is Recomendacao.INCONCLUSIVO
            assert alvo.motivo_inconclusivo == "dados_essenciais_ausentes"
            assert any(
                c.estado is EstadoCriterio.NAO_APLICAVEL
                for d in alvo.dimensoes
                for c in d.criterios
            )
        ids = {
            c.id
            for d in banco.resultado_graham.dimensoes
            for c in d.criterios
            if c.estado is EstadoCriterio.NAO_APLICAVEL
        }
        assert "gbs_g_liquidez_corrente" in ids
        seguro = _avaliar(_acao(setor="Seguradoras"))
        assert seguro.resultado_buffett.motivo_inconclusivo == "dados_essenciais_ausentes"

    def test_fii_papel_sem_credito_e_inconclusivo(self):
        resultado = _avaliar(
            _acao(
                ticker="HCRI11",
                classe="FII",
                subtipo="papel",
                pvp=Decimal("0.8"),
                p_ffo=Decimal("10"),
                dy=Decimal("0.12"),
            )
        )
        alvo = resultado.resultado_graham
        assert alvo.recomendacao is Recomendacao.INCONCLUSIVO
        assert alvo.motivo_inconclusivo == "dados_essenciais_ausentes"
        assert all(c.estado is EstadoCriterio.SEM_DADOS for d in alvo.dimensoes for c in d.criterios)

    def test_demais_classes_permanecem_inconclusivas(self):
        for kwargs in (
            {"classe": "FII", "subtipo": "hibrido"},
            {"classe": "FII", "subtipo": "fiagro"},
            {"classe": "FII", "subtipo": "fiinfra"},
            {"classe": "ETF", "subtipo": "etf"},
            {"classe": "DESCONHECIDO"},
        ):
            resultado = _avaliar(_acao(**kwargs))
            alvo = resultado.resultado_graham
            assert alvo.recomendacao is Recomendacao.INCONCLUSIVO, kwargs
            assert alvo.motivo_inconclusivo == "dados_essenciais_ausentes", kwargs


class TestFiiTijolo:
    def test_fii_tijolo_parcial_com_limitações_obrigatorias(self):
        resultado = _avaliar(_fii_tijolo())
        alvo = resultado.resultado_graham
        assert alvo.recomendacao is Recomendacao.OPORTUNIDADE
        assert resultado.perfil == "gb_simple_v1"
        texto_limites = " ".join(alvo.limitacoes).casefold()
        for termo in ("localização", "laudos", "concentração", "contratos", "governança"):
            assert termo in texto_limites
        assert any("parcial" in item for item in alvo.aproximacoes)

    def test_ffo_negativo_com_distribuicao_gera_evitar(self):
        resultado = _avaliar(
            _fii_tijolo(ffo_12m=Decimal("-10"), dividendos_12m=Decimal("5"))
        )
        alvo = resultado.resultado_graham
        criterio = next(
            c
            for c in alvo.qualidade.criterios
            if c.id == "gbs_ft_cobertura_ffo"
        )
        assert criterio.estado is EstadoCriterio.REPROVADO
        assert alvo.recomendacao is Recomendacao.EVITAR
        assert alvo.bloqueios_confirmados

    def test_ffo_ausente_nao_presume_cobertura(self):
        resultado = _avaliar(_fii_tijolo(ffo_12m=None))
        criterio = next(
            c
            for c in resultado.resultado_graham.qualidade.criterios
            if c.id == "gbs_ft_cobertura_ffo"
        )
        assert criterio.estado is EstadoCriterio.SEM_DADOS

    def test_vacancia_alta_reduz_qualidade(self):
        boa = _avaliar(_fii_tijolo(vacancia_media=Decimal("0.02")))
        ruim = _avaliar(_fii_tijolo(vacancia_media=Decimal("0.30")))
        criterio_ruim = next(
            c
            for c in ruim.resultado_graham.qualidade.criterios
            if c.id == "gbs_ft_vacancia"
        )
        assert criterio_ruim.escore == Decimal(0)
        assert ruim.resultado_graham.qualidade.pontuacao < boa.resultado_graham.qualidade.pontuacao

    def test_nav_invalido_nao_gera_desconto_positivo(self):
        resultado = _avaliar(_fii_tijolo(nav_ajustado=Decimal("0")))
        criterio = next(
            c
            for c in resultado.resultado_graham.preco.criterios
            if c.id == "gbs_ft_nav_desconto"
        )
        assert criterio.estado is EstadoCriterio.REPROVADO
        assert criterio.escore == Decimal(0)


class TestDeterminismo:
    def test_mesmas_entradas_geram_mesmo_resultado(self):
        dados = _acao()
        primeiro = _avaliar(dados)
        segundo = _avaliar(replace(dados))
        assert primeiro == segundo
        assert primeiro.execution_id == segundo.execution_id

    def test_avaliacao_inconclusiva_nao_e_evitar_por_falta_de_dado(self):
        resultado = _avaliar(
            _acao(
                liquidez_corrente=None,
                div_liquida_pl=None,
                div_bruta_pl=None,
                roe=None,
                roic=None,
                margem_operacional=None,
                margem_liquida=None,
                valor_mercado=None,
                volume_medio=None,
                ebit=None,
                receita=None,
                pl=None,
                pvp=None,
            )
        )
        assert resultado.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        assert CONFIANCA_INSUFICIENTE == "INSUFICIENTE"
