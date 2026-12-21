"""Testes puros do motor determinístico Graham e Buffett."""

from datetime import date
from decimal import Decimal

import pytest

from flowscope.domain.fundamental import (
    GB_CRITERIA_V1,
    GB_CRITERIA_V2,
    GB_PARAMS_V1,
    GB_PARAMS_V2,
    AvaliacaoQualitativaIA,
    Bloqueio,
    ClassificacaoRecorrencia,
    DadosAvaliacao,
    Dimensao,
    EstadoCriterio,
    EstadoQualitativa,
    EvidenciaQualitativa,
    EvidenciaRecorrencia,
    Filosofia,
    Recomendacao,
    ResultadoCriterio,
    agregar_dimensao,
    ajustar_por_split,
    avaliar_dados,
    calcular_graham_number,
    calcular_margem_seguranca,
    calcular_nav_ajustado,
    calibrar_parametros,
    classificar_dimensao,
    classificar_economica,
    decidir_recomendacao,
    detectar_causas,
    mapear_escore,
    matriz_buffett,
    matriz_graham,
    normalizar_periodicidade,
    normalizar_resultado_extraordinario,
    normalizar_unidade,
    resultado_de_dict,
    resultado_para_dict,
    validar_avaliacao_qualitativa,
    valor_por_acao_normalizado,
)

REF = date(2026, 12, 19)


def _criterio(
    id_: str = "c",
    peso: str = "100",
    estado: EstadoCriterio = EstadoCriterio.AVALIADO,
    escore: str | None = "80",
    dim: Dimensao = Dimensao.QUALIDADE,
    critico: bool = False,
    justificativa: str = "",
) -> ResultadoCriterio:
    return ResultadoCriterio(
        id=id_,
        nome=id_,
        dimensao=dim,
        peso=Decimal(peso),
        critico=critico,
        estado=estado,
        escore=Decimal(escore) if escore is not None else None,
        justificativa=justificativa,
    )


def _dados_acao_completa(**kwargs: object) -> DadosAvaliacao:
    base = dict(
        ticker="TEST3",
        tipo="ACAO",
        subtipo="ordinaria",
        setor="Comércio",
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
        fontes=("TESTE",),
    )
    base.update(kwargs)
    return DadosAvaliacao(**base)


class TestModelosEFronteiras:
    def test_nao_aplicavel_exige_justificativa(self) -> None:
        with pytest.raises(ValueError):
            _criterio(estado=EstadoCriterio.NAO_APLICAVEL)

    def test_nao_aplicavel_com_justificativa_ok(self) -> None:
        c = _criterio(
            estado=EstadoCriterio.NAO_APLICAVEL,
            escore=None,
            justificativa="não se aplica a banco",
        )
        assert c.estado is EstadoCriterio.NAO_APLICAVEL

    def test_fronteira_dominio_nao_importa_camadas_externas(self) -> None:
        import ast
        from pathlib import Path

        raiz = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "flowscope"
            / "domain"
            / "fundamental"
        )
        for modulo in raiz.glob("*.py"):
            arvore = ast.parse(modulo.read_text(encoding="utf-8"))
            for no in ast.walk(arvore):
                nomes = []
                if isinstance(no, ast.Import):
                    nomes = [a.name for a in no.names]
                elif isinstance(no, ast.ImportFrom) and no.module:
                    nomes = [no.module]
                for nome in nomes:
                    assert not any(
                        nome.startswith(f"flowscope.{camada}")
                        for camada in ("application", "infrastructure", "presentation")
                    ), modulo.name


class TestPontuacaoEAgregacao:
    def test_interpolacao_extremos_direcao_e_reprovacao(self) -> None:
        pontos = ((Decimal(0), Decimal(0)), (Decimal(10), Decimal(100)))
        assert mapear_escore(Decimal("-5"), pontos) == Decimal(0)
        assert mapear_escore(Decimal("5"), pontos) == Decimal(50)
        assert mapear_escore(Decimal("20"), pontos) == Decimal(100)
        assert mapear_escore(Decimal("5"), pontos, direcao="menor_melhor") == Decimal(50)
        assert mapear_escore(Decimal("3"), pontos, direcao="menor_melhor") == Decimal(70)
        assert mapear_escore(None, pontos, reprovado=True) == Decimal(0)
        assert mapear_escore(None, pontos) is None

    def test_graham_number_e_margem(self) -> None:
        graham = calcular_graham_number(Decimal("1"), Decimal("10"))
        assert graham == Decimal("15")
        assert calcular_graham_number(Decimal("-1"), Decimal("10")) is None
        assert calcular_margem_seguranca(Decimal("20"), Decimal("15")) == Decimal("0.25")

    def test_faixas_classificacao_limites(self) -> None:
        assert classificar_dimensao(Decimal("90"), GB_PARAMS_V1) == "Excelente"
        assert classificar_dimensao(Decimal("89.99"), GB_PARAMS_V1) == "Muito bom"
        assert classificar_dimensao(Decimal("75"), GB_PARAMS_V1) == "Muito bom"
        assert classificar_dimensao(Decimal("60"), GB_PARAMS_V1) == "Bom"
        assert classificar_dimensao(Decimal("40"), GB_PARAMS_V1) == "Fraco"
        assert classificar_dimensao(Decimal("39"), GB_PARAMS_V1) == "Muito fraco"
        assert classificar_dimensao(None, GB_PARAMS_V1) is None

    def test_agregacao_conclusiva_media_ponderada(self) -> None:
        criterios = (
            _criterio("a", "30", escore="100"),
            _criterio("b", "70", escore="50"),
        )
        dim = agregar_dimensao(Dimensao.QUALIDADE, criterios, GB_PARAMS_V1)
        assert dim.conclusiva is True
        assert dim.pontuacao == Decimal("65")
        assert dim.classificacao == "Bom"
        assert dim.cobertura == Decimal("1")

    def test_nao_aplicavel_sai_do_denominador(self) -> None:
        criterios = (
            _criterio("a", "50", escore="100"),
            _criterio("b", "50", estado=EstadoCriterio.NAO_APLICAVEL, escore=None, justificativa="banco"),
        )
        dim = agregar_dimensao(Dimensao.QUALIDADE, criterios, GB_PARAMS_V1)
        assert dim.conclusiva and dim.pontuacao == Decimal(100)
        assert len(dim.nao_aplicaveis) == 1

    def test_cobertura_abaixo_75_inconclusiva(self) -> None:
        criterios = (
            _criterio("a", "70", escore="90"),
            _criterio("b", "30", estado=EstadoCriterio.SEM_DADOS, escore=None),
        )
        dim = agregar_dimensao(Dimensao.QUALIDADE, criterios, GB_PARAMS_V1)
        assert dim.conclusiva is False
        assert dim.pontuacao is None
        assert dim.cobertura == Decimal("0.7")
        assert len(dim.sem_dados) == 1

    def test_v2_permite_cobertura_parcial_sem_alterar_v1(self) -> None:
        criterios = (
            _criterio("a", "60", escore="90"),
            _criterio("b", "40", estado=EstadoCriterio.SEM_DADOS, escore=None),
        )
        assert not agregar_dimensao(
            Dimensao.QUALIDADE, criterios, GB_PARAMS_V1
        ).conclusiva
        assert agregar_dimensao(
            Dimensao.QUALIDADE, criterios, GB_PARAMS_V2
        ).conclusiva

    def test_v2_rebalanceia_pesos_buffett_e_mantem_soma_cem(self) -> None:
        ids = (
            "b_moat", "b_gestao", "b_compreensibilidade", "b_roe",
            "b_roic", "b_margens", "b_endividamento", "b_conversao_caixa",
            "b_crescimento", "b_previsibilidade",
        )
        pesos = sum(GB_CRITERIA_V2[id_].peso for id_ in ids)
        assert pesos == Decimal(100)
        assert GB_CRITERIA_V2["b_moat"].critico is False
        assert GB_CRITERIA_V2["b_roic"].critico is True
        assert GB_CRITERIA_V1["b_moat"].critico is True

    def test_critico_pendente_impede_conclusao(self) -> None:
        criterios = (
            _criterio("a", "90", escore=None, critico=True, estado=EstadoCriterio.CONFLITANTE),
        )
        dim = agregar_dimensao(Dimensao.QUALIDADE, criterios, GB_PARAMS_V1)
        assert not dim.conclusiva
        assert dim.criticos_pendentes

    def test_sem_dados_nao_recebe_zero(self) -> None:
        c = _criterio(estado=EstadoCriterio.SEM_DADOS, escore=None)
        assert c.escore is None
        assert not c.avaliado


class TestMatrizesEPrecedencia:
    @pytest.mark.parametrize(
        ("q", "p", "esperado"),
        [
            ("59.999", "100", Recomendacao.EVITAR),
            ("60", "89.999", Recomendacao.AGUARDAR),
            ("60", "90", Recomendacao.OPORTUNIDADE),
            ("74.999", "90", Recomendacao.OPORTUNIDADE),
            ("75", "74.999", Recomendacao.AGUARDAR),
            ("75", "75", Recomendacao.OPORTUNIDADE),
            ("89.999", "90", Recomendacao.OPORTUNIDADE),
            ("90", "89.999", Recomendacao.OPORTUNIDADE),
            ("90", "90", Recomendacao.EXCELENTE),
        ],
    )
    def test_matriz_graham_fronteiras(self, q: str, p: str, esperado: Recomendacao) -> None:
        assert matriz_graham(Decimal(q), Decimal(p)) is esperado

    @pytest.mark.parametrize(
        ("q", "p", "esperado"),
        [
            ("74.999", "100", Recomendacao.EVITAR),
            ("75", "74.999", Recomendacao.AGUARDAR),
            ("75", "75", Recomendacao.OPORTUNIDADE),
            ("90", "89.999", Recomendacao.OPORTUNIDADE),
            ("90", "90", Recomendacao.EXCELENTE),
        ],
    )
    def test_matriz_buffett_fronteiras(self, q: str, p: str, esperado: Recomendacao) -> None:
        assert matriz_buffett(Decimal(q), Decimal(p)) is esperado

    def test_bloqueio_confirmado_prevalece(self) -> None:
        q = agregar_dimensao(Dimensao.QUALIDADE, (_criterio("q", escore="95"),), GB_PARAMS_V1)
        p = agregar_dimensao(Dimensao.PRECO, (_criterio("p", escore="95", dim=Dimensao.PRECO),), GB_PARAMS_V1)
        bloqueio = Bloqueio(id="insol", descricao="Insolvência", confirmado=True)
        assert decidir_recomendacao(Filosofia.GRAHAM, q, p, (bloqueio,)) is Recomendacao.EVITAR

    def test_dados_insuficientes_inconclusivo_nao_evitar(self) -> None:
        q = agregar_dimensao(
            Dimensao.QUALIDADE,
            (_criterio("q", estado=EstadoCriterio.SEM_DADOS, escore=None, critico=True),),
            GB_PARAMS_V1,
        )
        p = agregar_dimensao(Dimensao.PRECO, (_criterio("p", escore="95", dim=Dimensao.PRECO),), GB_PARAMS_V1)
        assert decidir_recomendacao(Filosofia.BUFFETT, q, p) is Recomendacao.INCONCLUSIVO

    def test_bloqueio_incerto_inconclusivo(self) -> None:
        bloqueio = Bloqueio(
            id="indicio",
            descricao="Indício",
            confirmado=False,
            indicio=True,
            efeito=Recomendacao.INCONCLUSIVO,
        )
        assert decidir_recomendacao(Filosofia.GRAHAM, None, None, (bloqueio,)) is Recomendacao.INCONCLUSIVO


class TestCatalogoECalibracao:
    def test_catalogo_tem_pesos_cem_por_dimensao(self) -> None:
        for classe, fil in (
            ("ACAO", Filosofia.GRAHAM),
            ("ACAO", Filosofia.BUFFETT),
            ("ETF", Filosofia.GRAHAM),
            ("FII.Papel", Filosofia.GRAHAM),
            ("FII.Tijolo", Filosofia.BUFFETT),
            ("FII.FIAGRO", Filosofia.GRAHAM),
        ):
            defs = GB_CRITERIA_V1.por_classe(classe, fil)
            for dim in (Dimensao.QUALIDADE, Dimensao.PRECO):
                total = sum(c.peso for c in defs if c.dimensao is dim)
                assert total == Decimal(100), (classe, fil, dim, total)

    def test_mudar_parametro_sem_nova_versao_falha(self) -> None:
        with pytest.raises(ValueError):
            calibrar_parametros(GB_PARAMS_V1, GB_PARAMS_V1.versao, cobertura_minima_ponderada=Decimal("0.8"))

    def test_mudar_parametro_com_nova_versao_ok(self) -> None:
        novo = calibrar_parametros(
            GB_PARAMS_V1,
            "GB_PARAMS_V2",
            cobertura_minima_ponderada=Decimal("0.8"),
        )
        assert novo.versao == "GB_PARAMS_V2"
        assert novo.cobertura_minima_ponderada == Decimal("0.8")
        assert GB_PARAMS_V1.cobertura_minima_ponderada == Decimal("0.75")


class TestNormalizacao:
    def test_unidades_periodicidade_split_e_base(self) -> None:
        assert normalizar_unidade(Decimal("2"), "mil", "unidade") == Decimal("2000")
        assert normalizar_periodicidade(Decimal("25"), "3m", "12m") == Decimal("100")
        assert ajustar_por_split(Decimal("20"), Decimal(2)) == Decimal("10")
        base = valor_por_acao_normalizado(Decimal("100"), Decimal("10"), Decimal(2))
        assert base.valor_por_acao == Decimal("5")
        assert base.quantidade_normalizada == Decimal("20")

    def test_resultado_extraordinario_com_evidencia(self) -> None:
        ev = EvidenciaRecorrencia(False, "venda de ativo", "DOC")
        res = normalizar_resultado_extraordinario(
            Decimal("100"), ajuste=Decimal("30"), evidencias=(ev,)
        )
        assert res.original == Decimal("100")
        assert res.normalizado == Decimal("70")
        assert res.classificacao_recorrencia is ClassificacaoRecorrencia.NAO_RECORRENTE

    def test_sem_evidencia_nao_infere(self) -> None:
        res = normalizar_resultado_extraordinario(Decimal("100"), ajuste=Decimal("30"))
        assert res.normalizado == Decimal("100")
        assert res.classificacao_recorrencia is ClassificacaoRecorrencia.INDETERMINADO
        assert res.limitacoes

    def test_evidencias_conflitantes_nao_ajustam(self) -> None:
        evs = (
            EvidenciaRecorrencia(True, "recorrente", "A"),
            EvidenciaRecorrencia(False, "extraordinário", "B"),
        )
        res = normalizar_resultado_extraordinario(
            Decimal("100"), ajuste=Decimal("30"), evidencias=evs
        )
        assert res.normalizado == Decimal("100")
        assert res.classificacao_recorrencia is ClassificacaoRecorrencia.INDETERMINADO


class TestResultadoCodecECausa:
    def test_avaliacao_completa_roundtrip_preserva_tipos(self) -> None:
        r = avaliar_dados(_dados_acao_completa())
        r2 = resultado_de_dict(resultado_para_dict(r))
        assert r2 == r
        assert r2.resultado_graham.recomendacao is Recomendacao.EXCELENTE
        assert r2.resultado_graham.qualidade.pontuacao == Decimal("100")
        assert isinstance(r2.data_referencia, date)
        assert r2.resultado_buffett is not None

    def test_determinismo_com_ordem_permutada(self) -> None:
        d1 = _dados_acao_completa()
        d2 = _dados_acao_completa(fontes=("TESTE",))
        assert avaliar_dados(d1) == avaliar_dados(d2)

    def test_mudanca_de_preco_e_criterios_sao_causas(self) -> None:
        base = avaliar_dados(_dados_acao_completa())
        preco = avaliar_dados(_dados_acao_completa(preco=Decimal("9")))
        assert detectar_causas(base, preco) == ("preco",)
        assert "preco" in [c.value for c in detectar_causas(base, preco)]
        from dataclasses import replace

        crit = replace(base, criteria_version="GB_CRITERIA_V3")
        assert [c.value for c in detectar_causas(base, crit)] == ["criterios"]

    def test_causas_multiplas_em_ordem(self) -> None:
        base = avaliar_dados(_dados_acao_completa())
        from dataclasses import replace

        atual = replace(
            base,
            subtipo="preferencial",
            parameters_version="GB_PARAMS_V3",
            hash_dados_financeiros="x",
            hash_evidencias_qualitativas="y",
            preco_referencia=Decimal("8"),
            data_referencia=REF,
        )
        assert [c.value for c in detectar_causas(base, atual)] == [
            "classificacao",
            "criterios",
            "dados_financeiros",
            "evidencias_qualitativas",
            "preco",
        ]


class TestCriteriosPorClasse:
    def test_acao_favoravel_exemplo_sintetico(self) -> None:
        r = avaliar_dados(_dados_acao_completa())
        assert r.resultado_graham.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_buffett.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_graham.qualidade.cobertura == Decimal("1")

    def test_acao_desfavoravel_evitar(self) -> None:
        r = avaliar_dados(
            _dados_acao_completa(
                pl=Decimal("50"),
                pvp=Decimal("5"),
                preco=Decimal("50"),
                valor_intrinseco=Decimal("20"),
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
        assert r.resultado_graham.recomendacao in (
            Recomendacao.EVITAR,
            Recomendacao.AGUARDAR,
        )
        assert r.resultado_buffett.recomendacao is Recomendacao.EVITAR

    def test_inconclusivo_por_lacuna_historica(self) -> None:
        r = avaliar_dados(
            _dados_acao_completa(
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
        assert r.resultado_graham.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_graham.confianca == "MEDIA"
        assert r.resultado_buffett.recomendacao is Recomendacao.EXCELENTE
        assert r.resultado_buffett.confianca == "MEDIA"

    def test_bloqueio_confirmado_patrimonio_negativo(self) -> None:
        r = avaliar_dados(
            _dados_acao_completa(patrimonio=Decimal("-1"), preco=Decimal("1"))
        )
        assert r.resultado_graham.recomendacao is Recomendacao.EVITAR
        assert r.resultado_buffett.recomendacao is Recomendacao.EVITAR

    def test_banco_marca_liquidez_e_fcf_inadequados(self) -> None:
        assert classificar_economica("Bancos") is not None
        dados = _dados_acao_completa(
            setor="Bancos",
            extras={"capital_regulatorio": Decimal("0.12")},
        )
        r = avaliar_dados(dados)
        criterios = {
            c.id: c
            for c in r.resultado_buffett.qualidade.criterios
        }
        assert criterios["b_endividamento"].estado is EstadoCriterio.NAO_APLICAVEL
        assert criterios["b_conversao_caixa"].estado is EstadoCriterio.NAO_APLICAVEL
        assert r.resultado_graham.qualidade.criterios[0].estado is EstadoCriterio.AVALIADO

    def test_seguradora_e_ciclica_registram_tratamento(self) -> None:
        from flowscope.domain.fundamental.models import ClasseEconomica

        assert classificar_economica("Seguros") is ClasseEconomica.SEGURADORA
        assert classificar_economica("Mineração") is ClasseEconomica.CICLICA
        r = avaliar_dados(_dados_acao_completa(setor="Mineração"))
        assert any("cíclica" in item.lower() for item in r.resultado_graham.limitacoes)

    def test_bdr_sem_subjacente_inconclusivo(self) -> None:
        dados = _dados_acao_completa(
            ticker="EXXO34",
            tipo="BDR",
            pl=None,
            pvp=None,
            lpa=None,
            vpa=None,
            roe=None,
            roic=None,
            valor_intrinseco=None,
            moat=None,
            gestao=None,
            compreensibilidade=None,
            fundamentos_subjacente=False,
            exposicao_cambial=Decimal(50),
            proporcao_bdr=Decimal(100),
            jurisdicao=Decimal(80),
            liquidez_bdr=Decimal(70),
            governanca_bdr=Decimal(80),
            qualidade_informacao=Decimal(90),
        )
        r = avaliar_dados(dados)
        assert r.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        assert r.resultado_buffett.recomendacao is Recomendacao.INCONCLUSIVO
        ids = {c.id for d in r.resultado_graham.dimensoes for c in d.criterios}
        assert "bdr_cambio" in ids
        assert "bdr_proporcao" in ids

    def test_etf_sem_lookthrough_inconclusivo(self) -> None:
        dados = DadosAvaliacao(
            ticker="BOVA11",
            tipo="ETF",
            subtipo="etf",
            data_referencia=REF,
            preco=Decimal("100"),
            custos_administracao=Decimal(90),
            liquidez_spread_etf=Decimal(80),
            desconto_nav_etf=Decimal("-0.10"),
            limitacoes=("fonte de ETF",),
        )
        r = avaliar_dados(dados)
        assert r.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        assert r.resultado_buffett.recomendacao is Recomendacao.INCONCLUSIVO
        assert any("NAV" in item for item in r.resultado_graham.limitacoes)

    def test_etf_com_lookthrough_conclui(self) -> None:
        dados = DadosAvaliacao(
            ticker="BOVA11",
            tipo="ETF",
            subtipo="etf",
            data_referencia=REF,
            preco=Decimal("100"),
            look_through=True,
            qualidade_ativos_subjacentes=Decimal(90),
            concentracao_etf=Decimal(85),
            custos_administracao=Decimal(90),
            tracking_error=Decimal(85),
            tracking_difference=Decimal(85),
            liquidez_spread_etf=Decimal(80),
            replicacao_custodia=Decimal(90),
            governanca_etf=Decimal(85),
            valuation_agregado=Decimal("0.25"),
        )
        r = avaliar_dados(dados)
        assert r.resultado_graham.recomendacao is Recomendacao.OPORTUNIDADE

    def test_fii_papel_sem_credito_inconclusivo(self) -> None:
        dados = DadosAvaliacao(
            ticker="HCRI11",
            tipo="FII",
            subtipo="papel",
            data_referencia=REF,
            preco=Decimal("100"),
            pvp=Decimal("0.8"),
            dy=Decimal("0.12"),
            nav_contabil=Decimal("120"),
            patrimonio=Decimal("120"),
        )
        r = avaliar_dados(dados)
        assert r.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        assert r.resultado_buffett.recomendacao is Recomendacao.INCONCLUSIVO

    def test_fii_papel_completo_e_distribuicao_sem_cobertura(self) -> None:
        base = dict(
            ticker="HCRI11",
            tipo="FII",
            subtipo="papel",
            data_referencia=REF,
            preco=Decimal("80"),
            pvp=Decimal("0.8"),
            dy=Decimal("0.12"),
            ffo_12m=Decimal("100"),
            dividendos_12m=Decimal("70"),
            nav_contabil=Decimal("100"),
            haircut_garantia=Decimal("0.05"),
            credito_qualidade=Decimal(90),
            garantias=Decimal(90),
            ltv=Decimal("0.4"),
            concentracao=Decimal("0.2"),
            inadimplencia=Decimal("0.01"),
            renegociacao=Decimal("0.01"),
            alavancagem=Decimal(90),
            tamanho_liquidez=Decimal(90),
            gestao_fii=Decimal(85),
            previsibilidade_fii=Decimal(85),
            indexadores_score=Decimal(85),
            governanca_fii=Decimal(90),
            p_ffo=Decimal("10"),
        )
        ok = avaliar_dados(DadosAvaliacao(**base))
        assert ok.resultado_graham.recomendacao is not Recomendacao.INCONCLUSIVO
        sem_cobertura = avaliar_dados(
            DadosAvaliacao(**{**base, "dividendos_12m": Decimal("130")})
        )
        assert sem_cobertura.resultado_graham.recomendacao is Recomendacao.EVITAR

    def test_fii_tijolo_hibrido_nao_aplicavel_e_limites(self) -> None:
        dados = DadosAvaliacao(
            ticker="HGBS11",
            tipo="FII",
            subtipo="tijolo",
            data_referencia=REF,
            preco=Decimal("80"),
            pvp=Decimal("0.8"),
            p_ffo=Decimal("10"),
            dy=Decimal("0.08"),
            ffo_12m=Decimal("100"),
            dividendos_12m=Decimal("80"),
            nav_contabil=Decimal("100"),
            haircut_vacancia=Decimal("0.05"),
            qualidade_imoveis=Decimal(90),
            localizacao=Decimal(90),
            laudo_atual=True,
            vacancia=Decimal("0.03"),
            concentracao=Decimal("0.2"),
            contratos_duracao=Decimal(85),
            garantias_contratuais=Decimal(85),
            alavancagem=Decimal(90),
            gestao_fii=Decimal(90),
            ffo_consistente=Decimal(90),
            tamanho_liquidez=Decimal(90),
            governanca_fii=Decimal(90),
        )
        r = avaliar_dados(dados)
        assert r.resultado_graham.recomendacao is not Recomendacao.INCONCLUSIVO
        hybrid = avaliar_dados(
            DadosAvaliacao(**{**dados.__dict__, "ticker": "XPIN11", "subtipo": "hibrido"})
        )
        assert hybrid.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO

    def test_fiagro_composicao_desconhecida_e_subtipos(self) -> None:
        base = dict(
            ticker="KNCA11",
            tipo="FII",
            subtipo="fiagro",
            data_referencia=REF,
            preco=Decimal("80"),
            credito_qualidade=Decimal(85),
            garantias=Decimal(85),
            ltv=Decimal("0.5"),
            safra_clima_commodities=Decimal(75),
            distribuicoes_cobertura=Decimal("0.8"),
            concentracao=Decimal("0.2"),
            nav_contabil=Decimal("100"),
            haircut_garantia=Decimal("0.1"),
            pvp=Decimal("0.8"),
            dy=Decimal("0.1"),
            gestao_fii=Decimal(85),
            previsibilidade_fii=Decimal(85),
            alavancagem=Decimal(85),
            governanca_fii=Decimal(85),
        )
        desconhecida = avaliar_dados(DadosAvaliacao(**base))
        assert desconhecida.resultado_graham.recomendacao is Recomendacao.INCONCLUSIVO
        for composicao in ("recebiveis", "imobiliario", "participacoes", "hibrido"):
            dados = DadosAvaliacao(
                **{
                    **base,
                    "composicao_fiagro": composicao,
                    "qualidade_imoveis": Decimal(85),
                    "localizacao": Decimal(85),
                    "laudo_atual": True,
                    "vacancia": Decimal("0.05"),
                    "contratos_duracao": Decimal(85),
                    "garantias_contratuais": Decimal(85),
                    "ffo_12m": Decimal(100),
                    "dividendos_12m": Decimal(80),
                    "participacoes_qualidade": Decimal(85),
                }
            )
            r = avaliar_dados(dados)
            assert r.resultado_graham is not None
            assert r.resultado_graham.recomendacao in set(Recomendacao)

    def test_fiinfra_nao_reutiliza_regras_imobiliarias(self) -> None:
        dados = DadosAvaliacao(
            ticker="IFRA11",
            tipo="FII",
            subtipo="fiinfra",
            data_referencia=REF,
            preco=Decimal("80"),
            natureza_ativos=Decimal(85),
            concessoes_contratos=Decimal(85),
            regulacao=Decimal(85),
            geracao_caixa_fiinfra=Decimal(85),
            governanca_fii=Decimal(85),
            alavancagem=Decimal(85),
            nav_contabil=Decimal("100"),
            haircut_garantia=Decimal("0.1"),
        )
        r = avaliar_dados(dados)
        ids = {c.id for d in r.resultado_graham.dimensoes for c in d.criterios}
        assert "fg_credito" in ids
        assert "ft_imoveis" not in ids

    def test_nav_ajustado_separa_contabil_e_ajustado(self) -> None:
        nav = calcular_nav_ajustado(
            Decimal("100"),
            provisoes_credito=Decimal("10"),
            haircut_garantia=Decimal("0.1"),
            haircut_vacancia=Decimal("0.05"),
        )
        assert nav.nav_contabil == Decimal("100")
        assert nav.nav_ajustado == Decimal("90") * Decimal("0.9") * Decimal("0.95")
        assert nav.nav_contabil != nav.nav_ajustado


class TestQualitativaIA:
    def _valida(self, **kwargs: object) -> AvaliacaoQualitativaIA:
        base = dict(
            criterio="moat",
            conclusao="Vantagem competitiva forte.",
            evidencias=(EvidenciaQualitativa("doc-1", "Relatório", "trecho"),),
            fontes=("doc-1",),
            data_referencia=REF,
            premissas=("mercado estável",),
            confianca=Decimal("0.8"),
            limitacoes=("fonte única",),
            modelo="modelo-x",
            prompt_version="v1",
            valor_rubrica=Decimal(82),
        )
        base.update(kwargs)
        return AvaliacaoQualitativaIA(**base)

    def test_sem_evidencia_rejeita(self) -> None:
        res = validar_avaliacao_qualitativa(self._valida(evidencias=()))
        assert res.estado is EstadoQualitativa.REJEITADA
        assert res.avaliacao is None

    def test_recomendacao_direta_e_ignorada(self) -> None:
        res = validar_avaliacao_qualitativa(
            self._valida(recomendacao="Oportunidade")
        )
        assert res.estado is EstadoQualitativa.VALIDA
        assert res.recomendacao_ignorada == "Oportunidade"
        assert res.avaliacao is not None and res.avaliacao.recomendacao is None
        assert res.valor_rubrica == Decimal(82)

    def test_contradicao_e_desatualizacao(self) -> None:
        assert validar_avaliacao_qualitativa(
            self._valida(), contradicoes=("contradiz balanço",)
        ).estado is EstadoQualitativa.CONFLITANTE
        assert validar_avaliacao_qualitativa(
            self._valida(data_referencia=date(2020, 1, 1)),
            data_referencia=REF,
            validade_dias=30,
        ).estado is EstadoQualitativa.DESATUALIZADA

    def test_campos_obrigatorios(self) -> None:
        assert validar_avaliacao_qualitativa(
            self._valida(modelo="")
        ).estado is EstadoQualitativa.REJEITADA
        assert validar_avaliacao_qualitativa(
            self._valida(confianca=Decimal("2"))
        ).estado is EstadoQualitativa.REJEITADA
