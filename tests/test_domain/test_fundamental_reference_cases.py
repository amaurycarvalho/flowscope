"""Casos de referência sintéticos e fictícios para o motor Graham/Buffett.

Nenhum valor neste módulo representa dado financeiro real de qualquer ativo.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from flowscope.domain.fundamental import (
    DadosAvaliacao,
    Dimensao,
    EstadoCriterio,
    Filosofia,
    ParametrosGB,
    Recomendacao,
    ResultadoCriterio,
    agregar_dimensao,
    avaliar_dados,
    decidir_recomendacao,
)

REF = date(2026, 12, 19)


def _ficticio(**kwargs: object) -> DadosAvaliacao:
    base = dict(
        ticker="FICT3",
        tipo="ACAO",
        setor="Comércio Fictício",
        data_referencia=REF,
        preco=Decimal("10"),
        pl=Decimal("10"),
        pvp=Decimal("1"),
        lpa=Decimal("1"),
        vpa=Decimal("10"),
        roe=Decimal("0.15"),
        roic=Decimal("0.15"),
        liquidez_corrente=Decimal("2"),
        div_bruta_pl=Decimal("0.3"),
        valor_mercado=Decimal("1000000000"),
        volume_medio=Decimal("5000000"),
        dy=Decimal("0.06"),
        dy_cobertura_confirmada=True,
        anos_lucro_positivo_10=10,
        anos_dividendos_consecutivos=20,
        cagr_lpa_10a=Decimal("0.05"),
        moat=Decimal(85),
        gestao=Decimal(80),
        compreensibilidade=Decimal(90),
        roe_medio_5a=Decimal("0.15"),
        margem_operacional_media_5a=Decimal("0.15"),
        fcf_lucro_ratio=Decimal("0.9"),
        cagr_receita_lpa=Decimal("0.08"),
        previsibilidade=Decimal(80),
        valor_intrinseco=Decimal("20"),
        fontes=("FICTICIO",),
    )
    base.update(kwargs)
    return DadosAvaliacao(**base)


class TestCasosReferenciaFicticios:
    def test_favoravel_ficticio(self) -> None:
        r = avaliar_dados(_ficticio())
        assert r.resultado_graham.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_buffett.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_graham.qualidade.pontuacao == Decimal("100")

    def test_desfavoravel_ficticio(self) -> None:
        r = avaliar_dados(
            _ficticio(
                preco=Decimal("50"),
                valor_intrinseco=Decimal("20"),
                pl=Decimal("50"),
                pvp=Decimal("5"),
                moat=Decimal(0),
                gestao=Decimal(0),
                compreensibilidade=Decimal(0),
                roe_medio_5a=Decimal(0),
                roic=Decimal("0.01"),
                margem_operacional_media_5a=Decimal(0),
                fcf_lucro_ratio=Decimal(0),
                cagr_receita_lpa=Decimal("-0.1"),
                previsibilidade=Decimal(0),
                div_liquida_pl=Decimal("3"),
            )
        )
        assert r.resultado_buffett.recomendacao is Recomendacao.EVITAR
        assert r.resultado_graham.recomendacao in (
            Recomendacao.EVITAR,
            Recomendacao.AGUARDAR,
        )

    def test_limitrofe_ficticio_na_matriz(self) -> None:
        q_graham = agregar_dimensao(
            Dimensao.QUALIDADE,
            (ResultadoCriterio("q", "q", Dimensao.QUALIDADE, Decimal(100), True, EstadoCriterio.AVALIADO, Decimal("68")),),
            ParametrosGB("TESTE"),
        )
        p_graham = agregar_dimensao(
            Dimensao.PRECO,
            (ResultadoCriterio("p", "p", Dimensao.PRECO, Decimal(100), True, EstadoCriterio.AVALIADO, Decimal("92")),),
            ParametrosGB("TESTE"),
        )
        q_buffett = agregar_dimensao(
            Dimensao.QUALIDADE,
            (ResultadoCriterio("q", "q", Dimensao.QUALIDADE, Decimal(100), True, EstadoCriterio.AVALIADO, Decimal("68")),),
            ParametrosGB("TESTE"),
        )
        p_buffett = agregar_dimensao(
            Dimensao.PRECO,
            (ResultadoCriterio("p", "p", Dimensao.PRECO, Decimal(100), True, EstadoCriterio.AVALIADO, Decimal("92")),),
            ParametrosGB("TESTE"),
        )
        assert decidir_recomendacao(Filosofia.GRAHAM, q_graham, p_graham) is Recomendacao.OPORTUNIDADE
        assert decidir_recomendacao(Filosofia.BUFFETT, q_buffett, p_buffett) is Recomendacao.EVITAR

    def test_inconclusivo_ficticio_por_lacuna(self) -> None:
        r = avaliar_dados(
            _ficticio(
                liquidez_corrente=None,
                div_bruta_pl=None,
                valor_intrinseco=None,
                anos_lucro_positivo_10=None,
                anos_dividendos_consecutivos=None,
                cagr_lpa_10a=None,
                roe_medio_5a=None,
                margem_operacional_media_5a=None,
                fcf_lucro_ratio=None,
                cagr_receita_lpa=None,
                previsibilidade=None,
            )
        )
        assert r.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        assert r.resultado_buffett.recomendacao is Recomendacao.INCONCLUSIVO

    def test_determinismo_com_ordem_de_entradas_permutada(self) -> None:
        a = _ficticio(extras={"b": 2, "a": 1})
        b = _ficticio(extras={"a": 1, "b": 2})
        assert avaliar_dados(a) == avaliar_dados(b)
        criterios = (
            ResultadoCriterio("a", "a", Dimensao.QUALIDADE, Decimal(30), False, EstadoCriterio.AVALIADO, Decimal(90)),
            ResultadoCriterio("b", "b", Dimensao.QUALIDADE, Decimal(70), False, EstadoCriterio.AVALIADO, Decimal(50)),
        )
        d1 = agregar_dimensao(Dimensao.QUALIDADE, criterios, ParametrosGB("T"))
        d2 = agregar_dimensao(Dimensao.QUALIDADE, tuple(reversed(criterios)), ParametrosGB("T"))
        assert d1.pontuacao == d2.pontuacao

    def test_resultado_nao_tem_recomendacao_combinada(self) -> None:
        r = avaliar_dados(_ficticio())
        assert not hasattr(r, "recomendacao_combina")
        assert r.recomendacao(Filosofia.GRAHAM) is not None
        assert r.recomendacao(Filosofia.BUFFETT) is not None
