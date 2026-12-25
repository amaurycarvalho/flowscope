"""Testes da classificação neutra de falhas e do desfecho dos adaptadores."""

from datetime import date

import requests

from flowscope.application.fundamental_aquisicao import CategoriaFalha
from flowscope.domain.fii.errors import TickerNaoEncontrado
from flowscope.infrastructure.fii.fundamentus.errors import (
    LayoutChanged,
    NetworkError,
    TickerNotFound,
)
from flowscope.infrastructure.fundamental_falhas import (
    classificar_falha_excecao,
)

REFERENCIA = date(2026, 9, 4)


def _http_error(status: int) -> requests.HTTPError:
    resposta = requests.Response()
    resposta.status_code = status
    return requests.HTTPError(response=resposta)


class TestClassificacaoFalhas:
    def test_ticker_inexistente(self):
        assert (
            classificar_falha_excecao(TickerNotFound("X"))
            is CategoriaFalha.TICKER_INEXISTENTE
        )
        assert (
            classificar_falha_excecao(TickerNaoEncontrado("X"))
            is CategoriaFalha.TICKER_INEXISTENTE
        )

    def test_layout(self):
        assert (
            classificar_falha_excecao(LayoutChanged("mudou"))
            is CategoriaFalha.LAYOUT
        )

    def test_conexao(self):
        assert (
            classificar_falha_excecao(NetworkError("fora"))
            is CategoriaFalha.CONEXAO
        )
        assert (
            classificar_falha_excecao(requests.ConnectionError("fora"))
            is CategoriaFalha.CONEXAO
        )
        assert (
            classificar_falha_excecao(requests.Timeout("lento"))
            is CategoriaFalha.CONEXAO
        )
        assert (
            classificar_falha_excecao(TimeoutError("lento"))
            is CategoriaFalha.CONEXAO
        )
        assert (
            classificar_falha_excecao(_http_error(500))
            is CategoriaFalha.CONEXAO
        )
        assert (
            classificar_falha_excecao(_http_error(429))
            is CategoriaFalha.CONEXAO
        )

    def test_outra(self):
        assert (
            classificar_falha_excecao(RuntimeError("x"))
            is CategoriaFalha.OUTRA
        )
        assert (
            classificar_falha_excecao(_http_error(404))
            is CategoriaFalha.OUTRA
        )


class TestDesfechoAdaptadores:
    def test_fundamentus_mapeia_falhas_tipadas(self):
        from flowscope.infrastructure.fii.fundamentus.adapter import (
            FundamentusFundamentalDataProvider,
        )

        class _Provider:
            def __init__(self, erro):
                self.erro = erro

            def get_with_outcome(self, ticker):
                raise self.erro

        for erro, categoria in (
            (NetworkError("fora"), CategoriaFalha.CONEXAO),
            (TickerNotFound("X"), CategoriaFalha.TICKER_INEXISTENTE),
            (LayoutChanged("x"), CategoriaFalha.LAYOUT),
        ):
            adapter = FundamentusFundamentalDataProvider(
                provider=_Provider(erro)
            )
            campos, origem, desfecho = adapter.obter_com_desfecho(
                "HGBS11", REFERENCIA
            )
            assert campos == {}
            assert origem.value == "rede"
            assert desfecho.falhas[0].categoria is categoria

    def test_fundamentus_bdr_nao_e_fonte_tentada(self):
        from flowscope.infrastructure.fii.fundamentus.adapter import (
            FundamentusFundamentalDataProvider,
        )

        adapter = FundamentusFundamentalDataProvider(provider=object())
        campos, _, desfecho = adapter.obter_com_desfecho(
            "EXXO34", REFERENCIA
        )
        assert campos == {}
        assert desfecho.fontes_tentadas == ()
        assert desfecho.indisponibilidade_total_conexao is False

    def test_b3_mapeia_excecao_escapando(self):
        from flowscope.infrastructure.fii.b3_fundamental_provider import (
            B3FundamentalDataProvider,
        )

        class _Repo:
            def obter_nome(self, ticker):
                raise requests.ConnectionError("fora")

            def obter_informe(self, ticker, reference_date):
                raise AssertionError("não deve continuar")

            def obter_patrimonio(self, ticker, reference_date):
                return None

        adapter = B3FundamentalDataProvider(repository=_Repo())
        campos, _, desfecho = adapter.obter_com_desfecho(
            "HGBS11", REFERENCIA
        )
        assert campos == {}
        assert (
            desfecho.falhas[0].categoria is CategoriaFalha.CONEXAO
        )

    def test_cvm_mapeia_excecao_e_mantem_obter_tolerante(self):
        from flowscope.infrastructure.fii.cvm_fund_data_provider import (
            CvmAnnualFundDataProvider,
        )

        class _Repo:
            def get(self, *args, **kwargs):
                raise requests.ConnectionError("fora")

        provider = CvmAnnualFundDataProvider(
            repository=_Repo(),
            resolver=lambda ticker: type(
                "Identidade", (), {"cnpj_fundo_classe": "123"}
            )(),
        )
        assert provider.obter("HGBS11", REFERENCIA) == {}
        _, _, desfecho = provider.obter_com_desfecho(
            "HGBS11", REFERENCIA
        )
        assert (
            desfecho.falhas[0].categoria is CategoriaFalha.CONEXAO
        )
