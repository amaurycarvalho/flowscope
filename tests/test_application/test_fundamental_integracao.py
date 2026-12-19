"""Testes de integração da tabela, serviço, histórico e Mapa Mental."""

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal

from flowscope.application.fundamental.colunas import (
    PreferenciaColunasFundamental,
    colunas_com_conteudo,
    colunas_efetivas,
    preferencia_de_selecao,
)
from flowscope.application.fundamental.filtros import (
    OP_CONTEM_TEXTO,
    OP_IGUAL,
    FiltroFundamental,
    RegraFiltro,
    filtrar_linhas,
)
from flowscope.application.fundamental.linhas import (
    _COLUNAS,
    montar_csv,
    montar_linhas,
    valores_recomendacoes,
)
from flowscope.application.fundamental.mapa_mental import (
    SECAO_AVALIACAO_TITULO,
    compor_markdown_com_secao,
    construir_secao_avaliacao,
    montar_arvore_mapa_com_avaliacao,
)
from flowscope.application.fundamental.ordenacao import ordenar_tickers
from flowscope.application.fundamental.rating_service import (
    AvaliacaoFundamentalService,
)
from flowscope.domain.fundamental import (
    DadosAvaliacao,
    Filosofia,
    Recomendacao,
    ResultadoFilosofia,
    avaliar_dados,
)
from flowscope.domain.mapa_mental import (
    Classificacao,
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
)
from flowscope.infrastructure.fundamental.rating_store import (
    JsonFundamentalRatingStore,
)

REF = date(2026, 12, 19)
AGORA = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def _dados(**kwargs: object) -> DadosAvaliacao:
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
        fontes=("DOC-1", "TESTE"),
    )
    base.update(kwargs)
    return DadosAvaliacao(**base)


def _com_recomendacoes(
    graham: Recomendacao, buffett: Recomendacao
) -> object:
    base = avaliar_dados(_dados())
    assert base.resultado_graham is not None
    assert base.resultado_buffett is not None
    return replace(
        base,
        resultado_graham=replace(base.resultado_graham, recomendacao=graham),
        resultado_buffett=replace(base.resultado_buffett, recomendacao=buffett),
    )


def _linha_sintetica_recomendacoes(
    graham: str, buffett: str, ticker: str = "T3"
) -> tuple[str, ...]:
    dados = {coluna_id: "N/A" for coluna_id, _ in _COLUNAS}
    dados["ticker"] = ticker
    dados["graham"] = graham
    dados["buffett"] = buffett
    return tuple(dados[coluna_id] for coluna_id, _ in _COLUNAS)


class TestColunasERecomendacoes:
    def test_colunas_graham_buffett_em_posicao_exata_e_alinhamento(self):
        ids = [coluna_id for coluna_id, _ in _COLUNAS]
        assert ids.index("graham") == ids.index("p_pt") + 1
        assert ids.index("buffett") == ids.index("graham") + 1
        assert len(ids) == 36
        from flowscope.application.fundamental.linhas import _COLUNAS_DIREITA

        assert "graham" not in _COLUNAS_DIREITA
        assert "buffett" not in _COLUNAS_DIREITA

    def test_cinco_recomendacoes_e_na_sao_exibidas(self):
        for rec in Recomendacao:
            avaliacao = _com_recomendacoes(rec, rec)
            linhas = montar_linhas({"TEST3": {}}, avaliacoes={"TEST3": avaliacao})
            assert linhas[0][7] == rec.value
            assert linhas[0][8] == rec.value
        sem = montar_linhas({"TEST3": {}})
        assert sem[0][7] == "N/A" and sem[0][8] == "N/A"
        assert valores_recomendacoes(None, "TEST3") == ("N/A", "N/A")

    def test_valores_por_data_sao_do_resultado_persistido(self):
        store = JsonFundamentalRatingStore()
        service = AvaliacaoFundamentalService(store, now=lambda: AGORA)
        r1 = service.avaliar(_dados(preco=Decimal("10")), registrar=False)
        r2 = service.avaliar(_dados(preco=Decimal("9")), registrar=False)
        store.registrar(replace(r1, data_referencia=date(2026, 12, 18)))
        store.registrar(r2)
        atual = service.auditar("TEST3", REF)
        assert atual is not None
        linhas = montar_linhas({"TEST3": {}}, avaliacoes={"TEST3": atual})
        assert linhas[0][7] == atual.resultado_graham.recomendacao.value
        assert linhas[0][8] == atual.resultado_buffett.recomendacao.value


class TestOrdenacaoERecomendacoes:
    def _linhas(self) -> list[tuple[str, ...]]:
        valores = [
            ("T00", "Oportunidade", "Evitar"),
            ("T01", "Inconclusivo", "Aguardar preço"),
            ("T02", "N/A", "Oportunidade"),
            ("T03", "Evitar", "Excelente oportunidade"),
            ("T04", "Excelente oportunidade", "N/A"),
            ("T05", "Aguardar preço", "Inconclusivo"),
        ]
        return [
            _linha_sintetica_recomendacoes(g, b, t) for t, g, b in valores
        ]

    def test_ordem_crescente_e_decrescente(self):
        linhas = self._linhas()
        assert ordenar_tickers(linhas, "graham") == [
            "T03", "T05", "T00", "T04", "T01", "T02",
        ]
        assert ordenar_tickers(linhas, "graham", decrescente=True) == [
            "T04", "T00", "T05", "T03", "T01", "T02",
        ]
        assert ordenar_tickers(linhas, "buffett") == [
            "T00", "T01", "T02", "T03", "T05", "T04",
        ]
        assert ordenar_tickers(linhas, "buffett", decrescente=True) == [
            "T03", "T02", "T01", "T00", "T05", "T04",
        ]

    def test_empates_preservam_ordem_relativa(self):
        linhas = [
            _linha_sintetica_recomendacoes("Oportunidade", "Oportunidade", "A"),
            _linha_sintetica_recomendacoes("Oportunidade", "Oportunidade", "B"),
        ]
        assert ordenar_tickers(linhas, "graham") == ["A", "B"]
        assert ordenar_tickers(linhas, "graham", decrescente=True) == ["A", "B"]

    def test_csv_mantem_ordem_da_watchlist_e_36_colunas(self):
        csv = montar_csv({"PETR4": {}, "VALE3": {}})
        assert len(csv.split("\n")[0].split(";")) == 36
        assert csv.split("\n")[1].startswith("PETR4;")
        assert csv.split("\n")[2].startswith("VALE3;")


class TestFiltroEVisibilidade:
    def _linhas(self) -> list[tuple[str, ...]]:
        return [
            _linha_sintetica_recomendacoes("Oportunidade", "Aguardar preço"),
            _linha_sintetica_recomendacoes("Inconclusivo", "Oportunidade"),
            _linha_sintetica_recomendacoes("N/A", "N/A"),
        ]

    def test_filtro_igual_e_contem_e_na(self):
        linhas = self._linhas()
        assert [
            l[0]
            for l in filtrar_linhas(
                linhas,
                FiltroFundamental((RegraFiltro("Graham", OP_IGUAL, "Oportunidade"),)),
            )
        ] == ["T3"]
        assert [
            l[0]
            for l in filtrar_linhas(
                linhas,
                FiltroFundamental((RegraFiltro("Graham", OP_IGUAL, "N/A"),)),
            )
        ] == ["T3"]
        assert len(
            filtrar_linhas(
                linhas,
                FiltroFundamental((RegraFiltro("Graham", OP_IGUAL, "Inconclusivo"),)),
            )
        ) == 1
        assert len(
            filtrar_linhas(
                linhas,
                FiltroFundamental(
                    (RegraFiltro("Buffett", OP_CONTEM_TEXTO, "preço"),)
                ),
            )
        ) == 1

    def test_visibilidade_oculta_na_e_reexibe(self):
        linhas = [_linha_sintetica_recomendacoes("N/A", "N/A")]
        conteudo = colunas_com_conteudo(linhas)
        assert "graham" not in conteudo and "buffett" not in conteudo
        efetivas = colunas_efetivas(PreferenciaColunasFundamental(), linhas)
        assert "graham" not in efetivas and "buffett" not in efetivas
        pref = PreferenciaColunasFundamental(forcadas_visiveis=frozenset({"graham"}))
        efetivas2 = colunas_efetivas(pref, linhas)
        assert "graham" in efetivas2 and "buffett" not in efetivas2
        preferencia = preferencia_de_selecao(efetivas2 | {"buffett"}, linhas)
        assert "graham" in preferencia.forcadas_visiveis
        assert "buffett" in preferencia.forcadas_visiveis

    def test_visibilidade_visivel_com_conteudo_e_csv_completo(self):
        linhas = [_linha_sintetica_recomendacoes("Oportunidade", "N/A")]
        efetivas = colunas_efetivas(PreferenciaColunasFundamental(), linhas)
        assert "graham" in efetivas
        assert "buffett" not in efetivas
        csv = montar_csv(
            {"TEST3": {}},
            avaliacoes={"TEST3": {"graham": "Oportunidade", "buffett": "N/A"}},
        )
        assert len(csv.split("\n")[0].split(";")) == 36
        assert csv.split("\n")[1].split(";")[7] == "Oportunidade"
        assert csv.split("\n")[1].split(";")[8] == "N/A"


class TestServicoHistoricoECalibracao:
    def _service(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        return store, AvaliacaoFundamentalService(store, now=lambda: AGORA)

    def test_auditoria_e_evolucao_por_preco(self, tmp_path):
        store, service = self._service(tmp_path)
        r1 = service.avaliar(_dados(preco=Decimal("10")))
        r2 = service.avaliar(_dados(preco=Decimal("9")))
        assert service.auditar("TEST3", REF) == r2
        assert service.historico("TEST3") == [r1, r2]
        evolucao = service.evolucao("TEST3")
        assert len(evolucao) == 1
        assert [c.value for c in evolucao[0].causas] == ["preco"]
        assert evolucao[0].data == REF

    def test_calibracao_cria_nova_versao_sem_alterar_historico(self, tmp_path):
        store, service = self._service(tmp_path)
        r1 = service.avaliar(_dados())
        novos = service.calibrar_parametros(
            "GB_PARAMS_V3", cobertura_minima_ponderada=Decimal("0.80")
        )
        assert novos.versao == "GB_PARAMS_V3"
        r2 = service.avaliar(_dados())
        assert r2.parameters_version == "GB_PARAMS_V3"
        assert store.historico("TEST3") == [r1, r2]
        assert r1.parameters_version == "GB_PARAMS_V2"
        assert service.evolucao("TEST3")[0].causas[0].value == "criterios"

    def test_compactacao_exige_acao_explicita(self, tmp_path):
        store, service = self._service(tmp_path)
        for preco in ("10", "9", "8"):
            service.avaliar(_dados(preco=Decimal(preco)))
        assert len(store.historico("TEST3")) == 3
        assert store.compactar("TEST3", manter_ultimas=2) == 1
        assert len(store.historico("TEST3")) == 2


class TestMapaMentalFundamental:
    def _mapa(self, evidencia_id: str = "DOC-1", contradicao: bool = False) -> MapaMental:
        evidencia = Evidencia(
            id_fonte=evidencia_id,
            titulo="Documento",
            caminho_ou_url="doc.pdf",
            data="2026-12-01",
        )
        return MapaMental(
            ticker="TEST3",
            elementos=(
                ElementoMapa(
                    id="e1",
                    grupo=GrupoMapa.FATOS_RELEVANTES,
                    titulo="Fato econômico",
                    texto="Descrição.",
                    classificacao=Classificacao.HIPOTESE,
                    evidencias=(evidencia,),
                ),
            ),
        )

    def test_secao_tem_dois_nucleos_e_conteudo_completo(self):
        resultado = avaliar_dados(_dados())
        secao = construir_secao_avaliacao(resultado, [resultado], self._mapa())
        assert secao.titulo == SECAO_AVALIACAO_TITULO
        assert [no.rotulo for no in secao.nos] == ["Graham", "Buffett"]
        assert all(not no.filhos for no in secao.nos)
        texto = secao.markdown
        assert "## Avaliação fundamentalista — Graham & Buffett" in texto
        assert "### Graham" in texto and "### Buffett" in texto
        assert "Recomendação atual" in texto
        assert "Qualidade" in texto and "Preço" in texto
        assert "Cobertura ponderada" in texto
        assert "Critérios" in texto and "Evidências e fontes" in texto
        assert "Bloqueios e riscos" in texto and "Limitações" in texto
        assert "Evolução histórica" in texto
        assert "Sem mudanças anteriores registradas" in texto

    def test_conexao_por_evidencia_preserva_classificacao(self):
        resultado = avaliar_dados(_dados())
        secao = construir_secao_avaliacao(resultado, [resultado], self._mapa())
        assert any(c.elemento_id == "e1" for c in secao.conexoes)
        assert any(c.classificacao is Classificacao.HIPOTESE for c in secao.conexoes)
        assert "hipotese" in secao.markdown

    def test_contradicao_registrada(self):
        mapa = MapaMental(
            ticker="TEST3",
            elementos=self._mapa().elementos,
        )
        resultado = avaliar_dados(_dados())
        from dataclasses import replace as dc_replace

        dim = resultado.resultado_graham.qualidade
        criterio = dc_replace(
            dim.criterios[0],
            estado=dim.criterios[0].estado.__class__.CONFLITANTE,
        )
        nova_dim = dc_replace(dim, criterios=(criterio, *dim.criterios[1:]))
        novo_graham = dc_replace(resultado.resultado_graham, dimensoes=(nova_dim, *resultado.resultado_graham.dimensoes[1:]))
        novo = dc_replace(resultado, resultado_graham=novo_graham)
        secao = construir_secao_avaliacao(novo, [novo], mapa)
        assert secao.contradicoes
        assert "Contradição" in secao.markdown

    def test_evolucao_historica_com_data_e_causa(self):
        r1 = avaliar_dados(_dados(preco=Decimal("10")))
        r2 = _com_recomendacoes(Recomendacao.AGUARDAR, Recomendacao.AGUARDAR)
        r2 = replace(r2, data_referencia=REF, preco_referencia=Decimal("8"))
        secao = construir_secao_avaliacao(r2, [r1, r2])
        assert "2026-12-19" in secao.markdown
        assert "causa:" in secao.markdown
        assert "preco" in secao.markdown

    def test_sem_mapa_mantem_secao_e_orientacao(self):
        resultado = avaliar_dados(_dados())
        raiz, markdown = montar_arvore_mapa_com_avaliacao(
            None, resultado, [resultado], "TEST3", "Gere o mapa"
        )
        assert raiz is not None
        assert raiz.rotulo == "TEST3"
        assert raiz.filhos[0].rotulo == SECAO_AVALIACAO_TITULO
        assert raiz.filhos[1].chave == "orientacao"
        assert "Avaliação fundamentalista" in markdown
        vazio, texto = montar_arvore_mapa_com_avaliacao(None, None, [], "TEST3", "Gere")
        assert vazio is None and texto == ""

    def test_copia_inclui_mapa_e_secao_e_nao_muta_mapa(self):
        mapa = self._mapa()
        antes = mapa
        resultado = avaliar_dados(_dados())
        secao = construir_secao_avaliacao(resultado, [resultado], mapa)
        combinado = compor_markdown_com_secao("# Mapa Mental — TEST3", secao.markdown)
        assert "# Mapa Mental — TEST3" in combinado
        assert "## Avaliação fundamentalista — Graham & Buffett" in combinado
        assert combinado == compor_markdown_com_secao(
            "# Mapa Mental — TEST3", secao.markdown
        )
        assert mapa == antes

    def test_nao_aplicavel_e_sem_dados_em_grupos_distintos(self):
        dados = _dados(
            setor="Bancos",
            extras={"capital_regulatorio": Decimal("0.12")},
            roe_medio_5a=None,
            serie_roe_5a=(),
        )
        resultado = avaliar_dados(dados)
        secao = construir_secao_avaliacao(resultado)
        assert "#### Não aplicáveis" in secao.markdown
        assert "#### Dados ausentes" in secao.markdown
        assert "b_endividamento" not in secao.markdown  # usa nome, não id
        assert "Endividamento sustentável [NAO_APLICAVEL]" in secao.markdown
        assert "SEM_DADOS" in secao.markdown
