"""Testes do mapeamento de ``AnaliseFundamental`` para o pacote de avaliação."""

from datetime import date
from decimal import Decimal

from flowscope.application.fundamental.dados_analise import (
    dados_de_analise_fundamental,
)
from flowscope.domain.fii import (
    AnaliseFundamental,
    ClassificacaoAtivo,
    ClassificacaoExibicao,
    FonteClassificacao,
    MargensFii,
    MetricasFii,
    Quality,
    ResultadoMargem,
    SubTipoFii,
    TendenciaDividendo,
    TipoAtivo,
    UltimoDividendo,
)
from flowscope.domain.fundamental import Recomendacao, avaliar_dados

REF = date(2026, 12, 19)


def _analise(
    *,
    subtipo: SubTipoFii | None,
    exibicao: str,
    margens: MargensFii | None = None,
    metricas: MetricasFii | None = None,
) -> AnaliseFundamental:
    return AnaliseFundamental(
        ticker="TEST11",
        nome="Fundo Teste",
        classificacao=ClassificacaoAtivo(
            ticker="TEST11",
            tipo=TipoAtivo.FII,
            sub_tipo=subtipo,
            fonte=FonteClassificacao.CVM,
        ),
        ultimo_dividendo=UltimoDividendo(
            data_com=None,
            valor=None,
            valor_anterior=None,
            tendencia=TendenciaDividendo.N_A,
        ),
        dividendos_12m_por_cota=Decimal("1"),
        metricas=metricas,
        margens=margens,
        cotacao=Decimal("10"),
        vp_cota=Decimal("20"),
        classificacao_exibicao=ClassificacaoExibicao(
            tipo="FII", sub_tipo=exibicao
        ),
        cotas=Decimal("100"),
        data_referencia=REF,
    )


def _margens(dividendos_ffo: str) -> MargensFii:
    vazio = ResultadoMargem(None)
    return MargensFii(
        ffo_receita_12m=vazio,
        ffo_receita_3m=vazio,
        dividendos_receita_12m=vazio,
        dividendos_receita_3m=vazio,
        dividendos_ffo_12m=ResultadoMargem(Decimal(dividendos_ffo)),
        dividendos_ffo_3m=vazio,
    )


def _analise_acao(
    *,
    classe: TipoAtivo = TipoAtivo.ACAO,
    exibicao_tipo: str = "Papel",
    exibicao_subtipo: str = "ON, Energia Elétrica, Energia Elétrica",
) -> AnaliseFundamental:
    return AnaliseFundamental(
        ticker="TEST3",
        nome="Companhia Teste",
        classificacao=ClassificacaoAtivo(
            ticker="TEST3",
            tipo=classe,
            sub_tipo=None,
            fonte=FonteClassificacao.NAO_CLASSIFICAVEL,
        ),
        ultimo_dividendo=UltimoDividendo(
            data_com=None,
            valor=None,
            valor_anterior=None,
            tendencia=TendenciaDividendo.N_A,
        ),
        dividendos_12m_por_cota=None,
        metricas=MetricasFii(
            market_value=None,
            ffo_yield=None,
            dividend_yield=Decimal("0.06"),
            p_ffo=None,
            p_vp=Decimal("1"),
            ffo_momentum=None,
            ffo_trend=None,
            ffo_trend_change=None,
            ffo_payout=None,
            quality=Quality.PARTIAL,
            warnings=(),
            evidence=(),
        ),
        cotacao=Decimal("10"),
        vp_cota=Decimal("10"),
        p_l=Decimal("10"),
        lpa=Decimal("1"),
        roe=Decimal("0.15"),
        roic=Decimal("0.12"),
        margem_operacional=Decimal("0.18"),
        classificacao_exibicao=ClassificacaoExibicao(
            tipo=exibicao_tipo, sub_tipo=exibicao_subtipo
        ),
        cotas=Decimal("100"),
        data_referencia=REF,
        liquidez_corrente=Decimal("2"),
        div_bruta_pl=Decimal("0.3"),
        div_liquida_pl=Decimal("0.4"),
        div_liquida_ebitda=Decimal("1.0"),
        margem_bruta=Decimal("0.4"),
        margem_liquida=Decimal("0.2"),
        ebit=Decimal("200"),
        receita=Decimal("1000"),
        lucro_liquido=Decimal("100"),
        volume_medio=Decimal("5000000"),
        ev_ebit=Decimal("5"),
    )


class TestDadosDeAnaliseFundamental:
    def test_sem_subtipo_usa_rotulo_de_exibicao(self):
        dados = dados_de_analise_fundamental(
            _analise(subtipo=None, exibicao="Tijolo: Logística, Ativa")
        )
        assert dados.sub_tipo == "tijolo"

    def test_subtipo_desconhecido_usa_rotulo_de_exibicao(self):
        dados = dados_de_analise_fundamental(
            _analise(
                subtipo=SubTipoFii.DESCONHECIDO,
                exibicao="Papel: Multicategoria, Ativa",
            )
        )
        assert dados.sub_tipo == "papel"

    def test_valor_de_mercado_derivado_de_preco_e_cotas(self):
        metricas = MetricasFii(
            market_value=None,
            ffo_yield=None,
            dividend_yield=None,
            p_ffo=None,
            p_vp=None,
            ffo_momentum=None,
            ffo_trend=None,
            ffo_trend_change=None,
            ffo_payout=None,
            quality=Quality.PARTIAL,
            warnings=(),
            evidence=(),
        )
        dados = dados_de_analise_fundamental(
            _analise(
                subtipo=SubTipoFii.TIJOLO,
                exibicao="Tijolo: Logística, Ativa",
                metricas=metricas,
            )
        )
        assert dados.valor_mercado == Decimal("1000")

    def test_cobertura_de_tijolo_reutiliza_margem_do_ffo(self):
        dados = dados_de_analise_fundamental(
            _analise(
                subtipo=SubTipoFii.TIJOLO,
                exibicao="Tijolo: Logística, Ativa",
                margens=_margens("1.2"),
            )
        )
        assert dados.distribuicoes_cobertura == Decimal("1.2")
        resultado = avaliar_dados(dados)
        assert resultado.resultado_graham is not None
        assert resultado.resultado_graham.recomendacao is Recomendacao.EVITAR

    def test_papel_nao_presume_ffo(self):
        dados = dados_de_analise_fundamental(
            _analise(
                subtipo=SubTipoFii.PAPEL,
                exibicao="Papel: Multicategoria, Ativa",
                margens=_margens("0.8"),
            )
        )
        assert dados.distribuicoes_cobertura is None

    def test_unit_desconhecida_usa_rotulo_e_campos_brutos(self):
        dados = dados_de_analise_fundamental(_analise_acao())
        assert dados.classe == "ACAO"
        assert dados.setor == "Energia Elétrica"
        assert dados.liquidez_corrente == Decimal("2")
        assert dados.div_bruta_pl == Decimal("0.3")
        assert dados.margem_operacional == Decimal("0.18")
        assert dados.volume_medio == Decimal("5000000")
        assert dados.ev_ebit == Decimal("5")
        assert dados.valor_intrinseco == Decimal("1") / Decimal("0.12")
        assert dados.dy_cobertura_confirmada is True
        assert dados.extras.get("proxy_corrente") is True
        assert any("GB_VALUATION_V1" in item for item in dados.limitacoes)

    def test_acao_com_dados_brutos_conclui_com_confianca_media(self):
        resultado = avaliar_dados(dados_de_analise_fundamental(_analise_acao()))
        assert resultado.resultado_graham is not None
        assert resultado.resultado_buffett is not None
        assert resultado.resultado_graham.confianca == "MEDIA"
        assert resultado.resultado_buffett.confianca == "MEDIA"
        assert resultado.parameters_version == "GB_PARAMS_V2"
        assert resultado.criteria_version == "GB_CRITERIA_V2"

    def test_vacancia_gera_nav_ajustado_parcial(self):
        dados = dados_de_analise_fundamental(
            _analise(
                subtipo=SubTipoFii.TIJOLO,
                exibicao="Tijolo: Logística, Ativa",
            )
        )
        assert dados.haircut_vacancia is None
        analise = _analise(
            subtipo=SubTipoFii.TIJOLO,
            exibicao="Tijolo: Logística, Ativa",
        )
        from dataclasses import replace

        dados2 = dados_de_analise_fundamental(
            replace(analise, vacancia_media=Decimal("0.1"))
        )
        assert dados2.haircut_vacancia == Decimal("0.1")
        assert any("NAV ajustado parcial" in item for item in dados2.limitacoes)
