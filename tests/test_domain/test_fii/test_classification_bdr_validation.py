from flowscope.domain.fii import (
    FonteClassificacao,
    TipoAtivo,
    classificar_ticker,
)
from flowscope.infrastructure.fii.bdr_classification import (
    BdrClassifier,
    ResultadoClassificacaoBdr,
)


class _Fundos:
    def __init__(self, dados):
        self._dados = dados

    def obter_empresa_listada(self, ticker):
        return self._dados.get(ticker)


class TestClassificacaoBdrValidada:
    def test_confirmado_por_b3_cvm(self):
        classificador = BdrClassifier(
            _Fundos(
                {
                    "EVEB31": {
                        "typeBDR": "DR2",
                        "cnpj": "12.345.678/0001-90",
                        "encontrado": True,
                    }
                }
            )
        )
        classificacao = classificar_ticker(
            "EVEB31", resolver_bdr=classificador
        )
        assert classificacao.tipo is TipoAtivo.BDR
        assert classificacao.fonte is FonteClassificacao.VALIDADA

    def test_derivativo_com_fonte_disponivel_nao_e_bdr(self):
        classificador = BdrClassifier(
            _Fundos(
                {
                    "DAPK35": {
                        "segmento": "Financeiro",
                        "isin": "BRBMEF123456",
                        "encontrado": True,
                    }
                }
            )
        )
        classificacao = classificar_ticker(
            "DAPK35", resolver_bdr=classificador
        )
        assert classificacao.tipo is not TipoAtivo.BDR
        assert classificacao.tipo is TipoAtivo.DESCONHECIDO

    def test_falha_de_b3_e_cvm_usa_heuristica_para_sufixos(self):
        def falha(_ticker):
            raise RuntimeError("fontes indisponíveis")

        for ticker in ("EXXO34", "GROP31"):
            classificacao = classificar_ticker(ticker, resolver_bdr=falha)
            assert classificacao.tipo is TipoAtivo.BDR
            assert classificacao.fonte is FonteClassificacao.HEURISTICA

    def test_inconclusao_explicita_usa_heuristica(self):
        classificacao = classificar_ticker(
            "GROP31",
            resolver_bdr=lambda _t: ResultadoClassificacaoBdr(None),
        )
        assert classificacao.tipo is TipoAtivo.BDR
        assert classificacao.fonte is FonteClassificacao.HEURISTICA

    def test_heuristica_aceita_sufixo_31_offline(self):
        assert classificar_ticker("GROP31").tipo is TipoAtivo.BDR
        assert classificar_ticker("EVEB31").tipo is TipoAtivo.BDR

    def test_nao_bdr_explicito_impede_heuristica(self):
        classificacao = classificar_ticker(
            "DAPK35", resolver_bdr=lambda _t: ResultadoClassificacaoBdr(False)
        )
        assert classificacao.tipo is TipoAtivo.DESCONHECIDO
