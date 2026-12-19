from datetime import date

from flowscope.domain.b3 import B3Fund
from flowscope.domain.cvm import RegistroClasseCvm
from flowscope.domain.fii import (
    ETFS_CONHECIDOS,
    FonteClassificacao,
    TipoAtivo,
    classificar_ticker,
)
from flowscope.infrastructure.fii.fund_classification import (
    CvmFundClassificationResolver,
)


class _RegistroFake:
    def __init__(self, registros=None, erro=False):
        self._registros = registros or {}
        self._erro = erro
        self.consultas = []

    def get(self, cnpj, reference_date=None):
        self.consultas.append(cnpj)
        if self._erro:
            raise RuntimeError("CVM indisponível")
        return self._registros.get(cnpj)


class _FundosFake:
    def __init__(self, fundos=None, tipos=None):
        self._fundos = fundos or {}
        self._tipos = tipos or {}

    def find_by_ticker(self, ticker):
        return self._fundos.get(ticker)

    def tipo_fundo(self, ticker):
        return self._tipos.get(ticker)


def _fundo(ticker: str, cnpj: str) -> B3Fund:
    return B3Fund(
        ticker=ticker,
        fnet_id="1",
        primary_id="0",
        name=ticker,
        trading_name=cnpj,
    )


def _resolver(registros=None, fundos=None, tipos=None, erro=False):
    return CvmFundClassificationResolver(
        registry=_RegistroFake(registros, erro=erro),
        fund_repository=_FundosFake(fundos, tipos),
    )


class TestClassificacaoCvmFundos:
    def test_fiim_classifica_como_etf(self):
        resolver = _resolver(
            registros={
                "41256573000168": RegistroClasseCvm(
                    cnpj_classe="41256573000168",
                    tipo_classe="FIIM",
                    situacao_classe="EM FUNCIONAMENTO NORMAL",
                )
            },
            fundos={"BITH11": _fundo("BITH11", "41.256.573/0001-68")},
            tipos={"BITH11": "ETF-CRIPTO"},
        )
        classificacao = classificar_ticker("BITH11", resolver_fundo_cvm=resolver)
        assert classificacao.tipo is TipoAtivo.ETF
        assert classificacao.fonte is FonteClassificacao.CVM

    def test_fii_classifica_como_fii(self):
        resolver = _resolver(
            registros={
                "99999999000199": RegistroClasseCvm(
                    cnpj_classe="99999999000199",
                    tipo_classe="FII",
                    situacao_classe="ATIVA",
                )
            },
            fundos={"ZZZZ11": _fundo("ZZZZ11", "99.999.999/0001-99")},
        )
        classificacao = classificar_ticker("ZZZZ11", resolver_fundo_cvm=resolver)
        assert classificacao.tipo is TipoAtivo.FII

    def test_classe_cancelada_nao_classifica(self):
        resolver = _resolver(
            registros={
                "41907631000176": RegistroClasseCvm(
                    cnpj_classe="41907631000176",
                    tipo_classe="FIIM",
                    situacao_classe="CANCELADA",
                )
            },
            fundos={"ETHE11": _fundo("ETHE11", "41.907.631/0001-76")},
            tipos={"ETHE11": "ETF-CRIPTO"},
        )
        classificacao = classificar_ticker("ETHE11", resolver_fundo_cvm=resolver)
        assert classificacao.tipo is TipoAtivo.DESCONHECIDO

    def test_classe_ausente_usa_categoria_b3(self):
        resolver = _resolver(
            registros={},
            fundos={"ETHE11": _fundo("ETHE11", "41.907.631/0001-76")},
            tipos={"ETHE11": "ETF-CRIPTO"},
        )
        assert (
            classificar_ticker("ETHE11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.ETF
        )

    def test_classe_ausente_sem_categoria_b3_nao_classifica(self):
        resolver = _resolver(
            registros={},
            fundos={"ETHE11": _fundo("ETHE11", "41.907.631/0001-76")},
        )
        assert (
            classificar_ticker("ETHE11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.DESCONHECIDO
        )

    def test_cvm_indisponivel_e_tolerada_e_segue_fluxo(self):
        resolver = _resolver(
            erro=True,
            fundos={"BITH11": _fundo("BITH11", "41.256.573/0001-68")},
        )
        classificacao = classificar_ticker(
            "BITH11",
            resolver_fundo_cvm=resolver,
            resolver_code_cvm=lambda _t: "123",
        )
        assert classificacao.tipo is TipoAtivo.ACAO

    def test_cvm_indisponivel_sem_code_cvm_fica_desconhecido(self):
        resolver = _resolver(erro=True)
        assert (
            classificar_ticker("BITH11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.DESCONHECIDO
        )

    def test_resolvers_separados_de_cnpj_e_cvm(self):
        chamadas = []

        def resolver_cnpj(ticker):
            chamadas.append(("cnpj", ticker))
            return "41.256.573/0001-68"

        def resolver_cvm(cnpj):
            chamadas.append(("cvm", cnpj))
            return "FIIM"

        classificacao = classificar_ticker(
            "BITH11", resolver_cnpj=resolver_cnpj, resolver_cvm=resolver_cvm
        )
        assert classificacao.tipo is TipoAtivo.ETF
        assert chamadas == [
            ("cnpj", "BITH11"),
            ("cvm", "41256573000168"),
        ]

    def test_taxonomia_e_lista_estatica_tem_precedencia(self):
        chamadas = []

        def resolver(_ticker):
            chamadas.append(_ticker)
            return TipoAtivo.FII

        assert (
            classificar_ticker("BOVA11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.ETF
        )
        assert (
            classificar_ticker("KNRI11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.FII
        )
        assert chamadas == []


class TestFallbackOfflineEtf:
    def test_ethe11_ausente_da_lista_e_classificado_por_b3_cvm(self):
        assert "ETHE11" not in ETFS_CONHECIDOS
        resolver = _resolver(
            registros={
                "41907631000176": RegistroClasseCvm(
                    cnpj_classe="41907631000176",
                    tipo_classe="FIIM",
                    situacao_classe="ATIVA",
                )
            },
            fundos={"ETHE11": _fundo("ETHE11", "41.907.631/0001-76")},
            tipos={"ETHE11": "ETF-CRIPTO"},
        )
        assert (
            classificar_ticker("ETHE11", resolver_fundo_cvm=resolver).tipo
            is TipoAtivo.ETF
        )

    def test_indisponibilidade_total_preserva_lista_estatica(self):
        def indisponivel(_ticker):
            raise RuntimeError("B3/CVM fora do ar")

        for ticker in ("HASH11", "BOVA11"):
            classificacao = classificar_ticker(
                ticker, resolver_fundo_cvm=indisponivel
            )
            assert classificacao.tipo is TipoAtivo.ETF
            assert classificacao.fonte is FonteClassificacao.TAXONOMIA_ETF


class TestTipoClasseDescritivo:
    def test_tipo_classe_real_fiim_vira_etf(self):
        from flowscope.infrastructure.fii.fund_classification import (
            _tipo_de_classe,
        )

        assert _tipo_de_classe("Classes de Cotas de Fundos FIIM") is TipoAtivo.ETF
        assert _tipo_de_classe("Classes de Cotas de Fundos FII") is TipoAtivo.FII
        assert _tipo_de_classe("Classes de Cotas de Fundos FIF") is None
