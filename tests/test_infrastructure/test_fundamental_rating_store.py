"""Testes do store JSONL append-only e do adaptador de ações."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from flowscope.domain.fundamental import (
    DadosAvaliacao,
    avaliar_dados,
    resultado_de_dict,
    serializar_resultado,
)
from flowscope.domain.fii.fundamentus import TIPO_ACAO, AtivoFundamental
from flowscope.infrastructure.fii.fundamentus.parser import parse_ativo
from flowscope.infrastructure.fundamental.acoes_adapter import (
    adaptar_acao_fundamentus,
)
from flowscope.infrastructure.fundamental.rating_store import (
    DIRETORIO_FUNDAMENTAL_RATINGS,
    JsonFundamentalRatingStore,
)

REF = date(2026, 12, 19)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _resultado(preco: str = "10", data: date = REF):
    dados = DadosAvaliacao(
        ticker="TEST3",
        tipo="ACAO",
        setor="Comércio",
        data_referencia=data,
        preco=Decimal(preco),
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
    return avaliar_dados(dados)


class TestStoreAppendOnly:
    def test_registrar_preserva_historico_em_linhas(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        r1 = _resultado("10", date(2026, 12, 18))
        r2 = _resultado("9", REF)
        store.registrar(r1)
        store.registrar("TEST3", r2)
        caminho = tmp_path / DIRETORIO_FUNDAMENTAL_RATINGS / "TEST3.jsonl"
        assert caminho.is_file()
        linhas = caminho.read_text(encoding="utf-8").splitlines()
        assert len(linhas) == 2
        assert resultado_de_dict(__import__("json").loads(linhas[0])) == r1
        assert store.historico("TEST3") == [r1, r2]
        assert store.tickers() == ["TEST3"]

    def test_tolera_linha_invalida(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        r1 = _resultado("10", date(2026, 12, 18))
        r2 = _resultado("9", REF)
        store.registrar(r1)
        caminho = store.caminho("TEST3")
        with caminho.open("a", encoding="utf-8") as fh:
            fh.write("{linha corrompida\n")
        store.registrar(r2)
        assert store.historico("TEST3") == [r1, r2]
        assert len(store.historico("TEST3", incluir_invalidos=True)) == 3

    def test_corrompido_no_inicio_nao_perde_validos(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        caminho = store.caminho("TEST3")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text("{invalido\n", encoding="utf-8")
        r = _resultado()
        store.registrar(r)
        assert store.historico("TEST3") == [r]
        assert len(caminho.read_text(encoding="utf-8").splitlines()) == 2

    def test_escrita_atomica_sem_temporarios(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        store.registrar(_resultado())
        assert not list(store.diretorio.glob("*.tmp"))

    def test_obter_mais_recente_por_data(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        r1 = _resultado("10", date(2026, 12, 18))
        r2 = _resultado("9", REF)
        store.registrar(r1)
        store.registrar(r2)
        assert store.obter("TEST3") == r2
        assert store.obter("TEST3", REF) == r2
        assert store.obter("TEST3", date(2026, 12, 18)) == r1
        assert store.auditar("TEST3", REF) == r2
        assert store.obter_exato("TEST3", date(2026, 12, 17)) is None

    def test_compactacao_so_explicita(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        for dia in (date(2026, 12, 1), date(2026, 12, 2), REF):
            store.registrar(_resultado(data=dia))
        assert len(store.historico("TEST3")) == 3
        removidas = store.compactar("TEST3", manter_ultimas=1)
        assert removidas == 2
        assert len(store.historico("TEST3")) == 1

    def test_compactar_por_data_mantem_recentes(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        for dia in (date(2026, 12, 1), REF):
            store.registrar(_resultado(data=dia))
        assert store.compactar("TEST3", antes_de=date(2026, 12, 10)) == 1
        assert store.historico("TEST3")[0].data_referencia == REF

    def test_serializacao_linha_legivel_e_roundtrip(self, tmp_path):
        store = JsonFundamentalRatingStore(tmp_path)
        r = _resultado()
        store.registrar(r)
        texto = store.caminho("TEST3").read_text(encoding="utf-8").strip()
        assert '"ticker": "TEST3"' in texto
        assert '"resultado_graham"' in texto
        assert serializar_resultado(r) == texto


class TestAdaptadorAcoes:
    def test_mapeia_campos_brutos_do_fundamentus(self):
        html = (FIXTURES / "fundamentus" / "acao_petr4.html").read_text(
            encoding="utf-8"
        )
        ativo = parse_ativo("PETR4", html)
        dados = adaptar_acao_fundamentus(ativo, REF)
        assert dados.ticker == "PETR4"
        assert dados.tipo == "ACAO"
        assert dados.preco == ativo.cotacao
        assert dados.fontes == ("FUNDAMENTUS",)
        assert dados.data_referencia == REF
        assert dados.volume_medio == ativo.volume_medio_2m
        assert dados.limitacoes
        assert dados.valor_mercado is not None
        assert dados.receita is not None
        assert dados.lucro_liquido is not None

    def test_adaptador_sem_series_gera_inconclusivo_sem_simular(self):
        html = (FIXTURES / "fundamentus" / "acao_petr4.html").read_text(
            encoding="utf-8"
        )
        ativo = parse_ativo("PETR4", html)
        r = avaliar_dados(adaptar_acao_fundamentus(ativo, REF))
        assert r.resultado_graham.recomendacao.value == "Inconclusivo"
        assert r.resultado_buffett.recomendacao.value == "Inconclusivo"
        assert "Séries históricas anuais" in " ".join(r.limitacoes)

    def test_mapeia_margens_divida_e_resultado(self):
        ativo = AtivoFundamental(
            ticker="TEST3",
            tipo=TIPO_ACAO,
            nome="Teste",
            cotacao=Decimal("10"),
            data_ultima_cotacao=REF,
            volume_medio_2m=Decimal("5000000"),
            cotas_emitidas=Decimal("1000000"),
            indicadores={
                "P/L": Decimal("10"),
                "P/VP": Decimal("1"),
                "Div. Yield": Decimal("6"),
                "LPA": Decimal("1"),
                "VPA": Decimal("10"),
                "ROE": Decimal("15"),
                "ROIC": Decimal("12"),
                "Marg. Bruta": Decimal("40"),
                "Marg. EBIT": Decimal("25"),
                "Marg. Líquida": Decimal("20"),
                "Liquidez Corr": Decimal("2"),
                "Dív Líq / Patrim": Decimal("0.4"),
                "EV / EBIT": Decimal("8"),
            },
            balanco={
                "Dív. Bruta": Decimal("200"),
                "Dív. Líquida": Decimal("150"),
                "Patrim. Líq": Decimal("500"),
            },
            demonstrativos_12m={
                "EBIT": Decimal("250"),
                "Lucro Líquido": Decimal("200"),
                "Receita": Decimal("1000"),
                "Rend. Distribuído": Decimal("60"),
                "FFO": Decimal("220"),
            },
            raw={"P/L": "10"},
        )
        dados = adaptar_acao_fundamentus(ativo, REF)
        assert dados.margem_bruta == Decimal("0.4")
        assert dados.margem_operacional == Decimal("0.25")
        assert dados.margem_liquida == Decimal("0.2")
        assert dados.liquidez_corrente == Decimal("2")
        assert dados.div_bruta_pl == Decimal("0.4")
        assert dados.div_liquida_pl == Decimal("0.4")
        assert dados.div_liquida_ebitda is not None
        assert dados.receita == Decimal("1000")
        assert dados.lucro_liquido == Decimal("200")
        assert dados.ebit == Decimal("250")
        assert dados.ffo_12m == Decimal("220")
        assert dados.ev_ebit == Decimal("8")
        assert dados.valor_mercado == Decimal("10000000")
