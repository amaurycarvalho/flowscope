"""Testes de aplicação, tabela, Mapa Mental e persistência simplificados."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from flowscope.application.fundamental.filtros import (
    OP_CONTEM_TEXTO,
    OP_IGUAL,
    FiltroFundamental,
    RegraFiltro,
    filtrar_linhas,
)
from flowscope.application.fundamental.linhas import montar_linhas
from flowscope.application.fundamental.ordenacao import ordenar_tickers
from flowscope.application.fundamental_simplificado.adapter import (
    dados_simplificados_de_analise,
)
from flowscope.application.fundamental_simplificado.apresentacao import (
    detalhar_avaliacao_simplificada,
    detalhar_filosofia_simplificada,
    textos_recomendacoes_simplificadas,
)
from flowscope.application.fundamental_simplificado.mapa_mental import (
    construir_secao_avaliacao_simplificada,
    montar_arvore_mapa_com_avaliacao_simplificada,
)
from flowscope.application.fundamental_simplificado.perfis import (
    PERFIL_COMPLETO,
    ProvedorPerfisFundamental,
)
from flowscope.application.fundamental_simplificado.service import (
    AvaliacaoFundamentalSimplificadaService,
)
from flowscope.domain.fii import (
    AnaliseFundamental,
    FiiSnapshot,
    MargensFii,
    MetricasFii,
    ResultadoMargem,
    TendenciaDividendo,
    UltimoDividendo,
    analisar_snapshot,
    classificar_ticker,
)
from flowscope.domain.fundamental import (
    DadosAvaliacao,
    avaliar_dados,
)
from flowscope.domain.fundamental_simplificado import (
    DadosSimplificado,
    Filosofia,
    Recomendacao,
    avaliar_simplificado,
)
from flowscope.infrastructure.fundamental.rating_store import (
    JsonFundamentalRatingStore,
)
from flowscope.infrastructure.fundamental_simplificado.rating_store import (
    JsonFundamentalSimplificadoStore,
)

REF = date(2026, 12, 19)
AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _dados(**kwargs: object) -> DadosSimplificado:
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


def _resultado(dados: DadosSimplificado | None = None):
    return avaliar_simplificado(dados or _dados(), data_avaliacao=AGORA)


class TestAdaptadorEServico:
    def test_adaptador_le_campos_sem_mutar_analise(self):
        analise = AnaliseFundamental(
            ticker="PETR4",
            nome="Petrobras",
            classificacao=classificar_ticker("PETR4"),
            ultimo_dividendo=UltimoDividendo(
                data_com=None,
                valor=None,
                valor_anterior=None,
                tendencia=TendenciaDividendo.N_A,
            ),
            dividendos_12m_por_cota=Decimal("1.5"),
            metricas=None,
            cotacao=Decimal("10"),
            vp_cota=Decimal("20"),
            p_l=Decimal("10"),
            cotas=Decimal("100"),
            patrimonio=Decimal("2000"),
            data_referencia=REF,
            lpa=Decimal("1"),
            roe=Decimal("0.15"),
            roic=Decimal("0.12"),
            liquidez_corrente=Decimal("1.5"),
            div_liquida_pl=Decimal("0.4"),
            ebit=Decimal("100"),
            receita=Decimal("500"),
            lucro_liquido=Decimal("50"),
        )
        antes = analise
        dados = dados_simplificados_de_analise(analise)
        assert analise == antes
        assert dados.ticker == "PETR4"
        assert dados.valor_mercado == Decimal("1000")
        assert dados.dividendos_12m == Decimal("150")
        assert dados.pvp == Decimal("0.5")
        assert dados.dy == Decimal("0.15")
        assert dados.ffo_12m is None
        assert any("Valor de mercado derivado" in item for item in dados.aproximacoes)

    def test_adaptador_fii_extrai_ffo_margem_nav_e_dividendos(self):
        metricas = analisar_snapshot(
            FiiSnapshot(
                ticker="HGBS11",
                reference_date=REF,
                price=Decimal("10"),
                shares_outstanding=Decimal("100"),
                net_asset_value=Decimal("1000"),
                ffo_12m=Decimal("100"),
                ffo_3m=Decimal("25"),
                dividends_12m=Decimal("70"),
            )
        )
        analise = AnaliseFundamental(
            ticker="HGBS11",
            nome="FII Teste",
            classificacao=classificar_ticker("HGBS11"),
            ultimo_dividendo=UltimoDividendo(
                data_com=None,
                valor=None,
                valor_anterior=None,
                tendencia=TendenciaDividendo.N_A,
            ),
            dividendos_12m_por_cota=Decimal("0.7"),
            metricas=metricas,
            margens=MargensFii(
                ffo_receita_12m=ResultadoMargem(Decimal("0.8")),
                ffo_receita_3m=ResultadoMargem(Decimal("0.8")),
                dividendos_receita_12m=ResultadoMargem(Decimal("0.5")),
                dividendos_receita_3m=ResultadoMargem(Decimal("0.5")),
                dividendos_ffo_12m=ResultadoMargem(Decimal("0.7")),
                dividendos_ffo_3m=ResultadoMargem(Decimal("0.7")),
            ),
            cotacao=Decimal("10"),
            vp_cota=Decimal("10"),
            cotas=Decimal("100"),
            patrimonio=Decimal("1000"),
            data_referencia=REF,
            cap_rate=Decimal("0.08"),
            vacancia_media=Decimal("0.02"),
            qtd_imoveis=10,
            receita=Decimal("125"),
        )
        dados = dados_simplificados_de_analise(analise)
        assert dados.classe == "FII"
        assert dados.subtipo == "tijolo"
        assert dados.ffo_12m == Decimal("100")
        assert dados.dividendos_12m == Decimal("70")
        assert dados.ffo_receita_12m == Decimal("0.8")
        assert dados.cap_rate == Decimal("0.08")
        assert dados.vacancia_media == Decimal("0.02")
        assert dados.nav_ajustado == Decimal("9.8")
        assert dados.p_ffo == Decimal("10")

    def test_adaptador_nao_altera_resultado_completo(self):
        full_dados = DadosAvaliacao(
            ticker="TEST3",
            tipo="ACAO",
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
            div_liquida_pl=Decimal("0.3"),
            lucro_liquido=Decimal("50"),
            receita=Decimal("500"),
            ebit=Decimal("100"),
            ffo_12m=None,
            fontes=("TESTE",),
        )
        antes = avaliar_dados(full_dados)
        analise = AnaliseFundamental(
            ticker="TEST3",
            nome="Teste",
            classificacao=classificar_ticker("TEST3"),
            ultimo_dividendo=UltimoDividendo(
                data_com=None,
                valor=None,
                valor_anterior=None,
                tendencia=TendenciaDividendo.N_A,
            ),
            dividendos_12m_por_cota=None,
            metricas=None,
            data_referencia=REF,
        )
        dados_simplificados_de_analise(analise)
        depois = avaliar_dados(full_dados)
        assert antes == depois

    def test_service_persiste_audita_e_detecta_causa_de_preco(self, tmp_path):
        store = JsonFundamentalSimplificadoStore(tmp_path)
        service = AvaliacaoFundamentalSimplificadaService(
            store, now=lambda: AGORA
        )
        r1 = service.avaliar(_dados(preco=Decimal("5")))
        r2 = service.avaliar(_dados(preco=Decimal("4")))
        assert store.diretorio == tmp_path / "fundamental-ratings-simple"
        assert service.auditar("TEST3") == r2
        assert service.historico("TEST3") == [r1, r2]
        evolucao = service.evolucao("TEST3")
        assert len(evolucao) == 1
        assert [c.value for c in evolucao[0].causas] == ["preco"]

    def test_service_lote_isola_falha_por_ticker(self, tmp_path):
        store = JsonFundamentalSimplificadoStore(tmp_path)
        service = AvaliacaoFundamentalSimplificadaService(store)
        analise = AnaliseFundamental(
            ticker="PETR4",
            nome="Petrobras",
            classificacao=classificar_ticker("PETR4"),
            ultimo_dividendo=UltimoDividendo(
                data_com=None,
                valor=None,
                valor_anterior=None,
                tendencia=TendenciaDividendo.N_A,
            ),
            dividendos_12m_por_cota=None,
            metricas=None,
        )
        resultado = service.avaliar_lote({"PETR4": analise})
        assert "PETR4" in resultado

    def test_codec_round_trip_preserva_resultado(self):
        from flowscope.domain.fundamental_simplificado.codec import (
            desserializar_avaliacao_simplificada,
            serializar_avaliacao_simplificada,
        )

        resultado = _resultado()
        texto = serializar_avaliacao_simplificada(resultado)
        assert desserializar_avaliacao_simplificada(texto) == resultado

    def test_store_tolera_linha_invalida_e_preserva_historico(self, tmp_path):
        store = JsonFundamentalSimplificadoStore(tmp_path)
        resultado = _resultado()
        store.registrar(resultado)
        caminho = store.caminho("TEST3")
        caminho.write_text(
            caminho.read_text(encoding="utf-8") + "{linha invalida}\n",
            encoding="utf-8",
        )
        assert store.historico("TEST3") == [resultado]
        assert len(store.historico("TEST3", incluir_invalidos=True)) == 2

    def test_store_simplificado_nao_mistura_com_store_completo(self, tmp_path):
        completo = JsonFundamentalRatingStore(tmp_path)
        simplificado = JsonFundamentalSimplificadoStore(tmp_path)
        assert completo.diretorio != simplificado.diretorio
        assert simplificado.tickers() == []
        simplificado.registrar(_resultado())
        assert completo.tickers() == []


class TestTabelaOrdenacaoFiltro:
    def test_colunas_exibem_recomendacao_com_confianca(self):
        resultado = _resultado()
        linhas = montar_linhas({"TEST3": {}}, avaliacoes={"TEST3": resultado})
        assert linhas[0][7].startswith("Oportunidade · confiança ")
        assert linhas[0][8].startswith("Oportunidade · confiança ")
        assert textos_recomendacoes_simplificadas(resultado)[0].startswith(
            "Oportunidade · confiança"
        )

    def test_ordenacao_desempata_por_confianca_e_mantem_inconclusivo_final(self):
        linhas = [
            ("A", "Oportunidade · confiança alta"),
            ("B", "Oportunidade · confiança baixa"),
            ("C", "Inconclusivo · dados insuficientes"),
            ("D", "N/A"),
        ]
        linhas_completas = [
            (ticker, *(valor, *(["N/A"] * 34)))
            for ticker, valor in linhas
        ]
        # Substitui a coluna Graham (índice 7) diretamente.
        linhas_completas = [
            (
                linha[0],
                *linha[1:7],
                dict(linhas)[linha[0]],
                *linha[8:],
            )
            for linha in linhas_completas
        ]
        assert ordenar_tickers(linhas_completas, "graham") == [
            "B", "A", "C", "D",
        ]
        assert ordenar_tickers(linhas_completas, "graham", decrescente=True) == [
            "A", "B", "C", "D",
        ]

    def test_filtro_compara_texto_completo_exibido(self):
        resultado = _resultado()
        linhas = montar_linhas({"TEST3": {}}, avaliacoes={"TEST3": resultado})
        assert (
            len(
                filtrar_linhas(
                    linhas,
                    FiltroFundamental(
                        (
                            RegraFiltro(
                                "Graham", OP_IGUAL, "Oportunidade"
                            ),
                        )
                    ),
                )
            )
            == 0
        )
        assert (
            len(
                filtrar_linhas(
                    linhas,
                    FiltroFundamental(
                        (
                            RegraFiltro(
                                "Graham", OP_CONTEM_TEXTO, "confiança"
                            ),
                        )
                    ),
                )
            )
            == 1
        )


class TestMapaMentalDetalheEPerfis:
    def _mapa(self):
        from flowscope.domain.mapa_mental import (
            Classificacao,
            ElementoMapa,
            Evidencia,
            GrupoMapa,
            MapaMental,
        )

        return MapaMental(
            ticker="TEST3",
            elementos=(
                ElementoMapa(
                    id="e1",
                    grupo=GrupoMapa.FATOS_RELEVANTES,
                    titulo="Fato",
                    texto="Texto",
                    classificacao=Classificacao.HIPOTESE,
                    evidencias=(
                        Evidencia(id_fonte="TESTE", titulo="Fonte", caminho_ou_url="x"),
                    ),
                ),
            ),
        )

    def test_secao_simplificada_exibe_perfil_confianca_e_aproximacoes(self):
        resultado = _resultado()
        secao = construir_secao_avaliacao_simplificada(resultado, [resultado])
        assert "GB_SIMPLE" not in secao.markdown.upper()
        assert "gb_simple" not in secao.markdown.lower()
        assert "Perfil ativo" not in secao.markdown
        assert "Oportunidade · confiança" in secao.markdown
        assert "cobertura" in secao.markdown.casefold()
        assert "Aproximações" in secao.markdown
        assert [no.rotulo for no in secao.nos] == ["Graham", "Buffett"]

    def test_secao_nao_mistura_historico_de_outro_perfil(self):
        r1 = _resultado()
        r2 = _resultado(_dados(preco=Decimal("4")))
        historico = [r1, r2]
        secao = construir_secao_avaliacao_simplificada(r2, historico)
        assert "GB_SIMPLE" not in secao.markdown.upper()
        assert "preco" in secao.markdown
        secao_vazia = construir_secao_avaliacao_simplificada(r2, [])
        assert "Sem mudanças anteriores registradas" in secao_vazia.markdown

    def test_mapa_sem_ia_mantem_secao_e_orientacao(self):
        resultado = _resultado()
        raiz, markdown = montar_arvore_mapa_com_avaliacao_simplificada(
            None, resultado, [resultado], "TEST3", "Gere o mapa"
        )
        assert raiz is not None
        assert raiz.filhos[0].rotulo == "Análise fundamentalista"
        assert raiz.filhos[1].chave == "orientacao"
        assert "GB_SIMPLE" not in markdown.upper()
        assert "Aproximações" in markdown

    def test_arvore_com_mapa_preserva_conexao_e_classificacao(self):
        resultado = _resultado()
        raiz, markdown = montar_arvore_mapa_com_avaliacao_simplificada(
            self._mapa(), resultado, [resultado], "TEST3"
        )
        assert raiz is not None
        assert "Conexões e contradições" in markdown
        assert "hipotese" in markdown

    def test_detalhamento_exibe_campos_auditaveis(self):
        resultado = _resultado()
        texto = detalhar_avaliacao_simplificada(resultado)
        for termo in (
            "Data de referência",
            "Critérios avaliados",
            "Critérios reprovados",
            "Pendências essenciais",
            "Limitações",
            "Interpretação",
        ):
            assert termo in texto
        assert "GB_SIMPLE" not in texto.upper()
        assert "Perfil:" not in texto
        assert "Recomendação atual" not in texto
        assert "Graham" in detalhar_filosofia_simplificada(
            resultado.resultado_graham
        )

    def test_provedor_usa_simplificado_como_padrao_sem_fallback(self, tmp_path):
        completo = JsonFundamentalRatingStore(tmp_path)
        simplificado = JsonFundamentalSimplificadoStore(tmp_path)
        provedor = ProvedorPerfisFundamental(
            simplificado_store=simplificado,
            completo_store=completo,
        )
        assert provedor.perfil_padrao == "gb_simple_v1"
        assert PERFIL_COMPLETO == "gb_complete_v1"
        assert provedor.obter("TEST3") is None
        assert provedor.obter_perfil("TEST3", PERFIL_COMPLETO) is None
        r = _resultado()
        simplificado.registrar(r)
        assert provedor.obter("TEST3") == r
        assert provedor.historico("TEST3") == [r]
        assert provedor.historico_perfil("TEST3", PERFIL_COMPLETO) == []
        assert provedor.detalhar("TEST3").startswith(
            "# Avaliação fundamentalista simplificada"
        )

    def test_provedor_usa_perfil_configurado_sem_fallback(self, tmp_path):
        completo = JsonFundamentalRatingStore(tmp_path)
        simplificado = JsonFundamentalSimplificadoStore(tmp_path)
        provedor = ProvedorPerfisFundamental(
            simplificado_store=simplificado,
            completo_store=completo,
            perfil_padrao="gb_complete_v1",
        )
        assert provedor.perfil_padrao == "gb_complete_v1"
        r_full = avaliar_dados(
            DadosAvaliacao(
                ticker="TEST3",
                tipo="ACAO",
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
                div_liquida_pl=Decimal("0.3"),
                lucro_liquido=Decimal("50"),
                receita=Decimal("500"),
                ebit=Decimal("100"),
                fontes=("TESTE",),
            )
        )
        completo.registrar(r_full)
        assert provedor.obter("TEST3") == r_full
        assert provedor.obter_perfil("TEST3", "gb_simple_v1") is None
