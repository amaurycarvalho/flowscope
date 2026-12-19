from datetime import date
from decimal import Decimal

from flowscope.application.fundamental_analysis import FundamentalAnalysisUseCase
from flowscope.application.fundamental_fallback import CompositeFundamentalProvider
from flowscope.application.fundamental.linhas import montar_linhas
from flowscope.application.fundamental_ports import (
    CAMPO_ADMINISTRADOR,
    CAMPO_CNPJ,
    CAMPO_DATA_REFERENCIA,
    CAMPO_GESTOR,
    CAMPO_NOME,
    CAMPO_PATRIMONIO,
    CampoFundamental,
)
from flowscope.domain.cvm import RegistroClasseCvm
from flowscope.infrastructure.fii.cvm_fund_data_provider import (
    CvmRegistroFundDataProvider,
)

REFERENCIA = date(2026, 12, 18)
CNPJ = "41256573000168"


class _RepoRegistro:
    def __init__(self, registro=None, erro=False):
        self._registro = registro
        self._erro = erro

    def get(self, cnpj, reference_date=None):
        if self._erro:
            raise RuntimeError("CVM indisponível")
        if cnpj != CNPJ:
            return None
        return self._registro


class _RepoFundamental:
    def obter_nome(self, ticker):
        return None

    def obter_proventos(self, ticker, reference_date):
        return []

    def obter_patrimonio(self, ticker, reference_date):
        return None


class _Fonte:
    def __init__(self, campos):
        self._campos = campos

    def obter(self, ticker, reference_date):
        return self._campos


def _registro():
    return RegistroClasseCvm(
        cnpj_classe=CNPJ,
        nome_classe="BITCOIN ETF",
        tipo_classe="FIIM",
        situacao_classe="EM FUNCIONAMENTO NORMAL",
        administrador="ADMIN CVM",
        gestor="GESTOR CVM",
        patrimonio_liquido=Decimal("1234567.89"),
        data_patrimonio=date(2026, 10, 31),
    )


def _provider(registro=None, erro=False):
    return CvmRegistroFundDataProvider(
        repository=_RepoRegistro(registro or _registro(), erro=erro),
        resolver=lambda _ticker: CNPJ,
    )


class TestProviderRegistroCvm:
    def test_preenche_campos_do_etf(self):
        campos = _provider().obter("HASH11", REFERENCIA)
        assert campos[CAMPO_NOME].valor == "BITCOIN ETF"
        assert campos[CAMPO_CNPJ].valor == CNPJ
        assert campos[CAMPO_ADMINISTRADOR].valor == "ADMIN CVM"
        assert campos[CAMPO_GESTOR].valor == "GESTOR CVM"
        assert campos[CAMPO_PATRIMONIO].valor == Decimal("1234567.89")
        assert campos[CAMPO_DATA_REFERENCIA].valor == date(2026, 10, 31)
        assert all(campo.fonte == "CVM" for campo in campos.values())

    def test_registro_ausente_retorna_vazio(self):
        provider = CvmRegistroFundDataProvider(
            repository=_RepoRegistro(None), resolver=lambda _t: CNPJ
        )
        assert provider.obter("HASH11", REFERENCIA) == {}

    def test_falha_da_cvm_e_tolerada(self):
        assert _provider(erro=True).obter("HASH11", REFERENCIA) == {}

    def test_registro_inativo_retorna_vazio(self):
        registro = RegistroClasseCvm(
            cnpj_classe=CNPJ,
            tipo_classe="FIIM",
            situacao_classe="CANCELADA",
        )
        assert (
            CvmRegistroFundDataProvider(
                repository=_RepoRegistro(registro),
                resolver=lambda _t: CNPJ,
            ).obter("HASH11", REFERENCIA)
            == {}
        )


class TestIntegracaoEnriquecimentoEtf:
    def test_analise_e_linha_exibem_dados_cvm(self):
        composto = CompositeFundamentalProvider([_provider()])
        caso = FundamentalAnalysisUseCase(
            _RepoFundamental(), fundamental_provider=composto
        )
        resultado = caso.execute(["HASH11"], REFERENCIA)[0]
        assert resultado.nome == "BITCOIN ETF"
        assert resultado.cnpj == CNPJ
        assert resultado.nome_administrador == "ADMIN CVM"
        assert resultado.nome_gestor == "GESTOR CVM"
        assert resultado.patrimonio == Decimal("1234567.89")
        assert resultado.data_referencia == date(2026, 10, 31)
        colunas = montar_linhas({"HASH11": resultado})[0]
        assert "CNPJ 41.256.573/0001-68" in colunas[35]
        assert "Administrador ADMIN CVM" in colunas[35]
        assert "Gestor GESTOR CVM" in colunas[35]

    def test_fonte_primaria_prevalece_sobre_cvm(self):
        primaria = _Fonte(
            {
                CAMPO_NOME: CampoFundamental("NOME FUNDAMENTUS", "FUNDAMENTUS"),
                CAMPO_PATRIMONIO: CampoFundamental(
                    Decimal("999"), "FUNDAMENTUS"
                ),
            }
        )
        composto = CompositeFundamentalProvider([primaria, _provider()])
        campos = composto.obter("HASH11", REFERENCIA)
        assert campos[CAMPO_NOME].valor == "NOME FUNDAMENTUS"
        assert campos[CAMPO_NOME].fonte == "FUNDAMENTUS"
        assert campos[CAMPO_PATRIMONIO].valor == Decimal("999")
        assert campos[CAMPO_ADMINISTRADOR].valor == "ADMIN CVM"

    def test_sem_dados_cvm_campos_ficam_na(self):
        caso = FundamentalAnalysisUseCase(
            _RepoFundamental(),
            fundamental_provider=CompositeFundamentalProvider(
                [
                    _Fonte({}),
                    CvmRegistroFundDataProvider(
                        repository=_RepoRegistro(erro=True),
                        resolver=lambda _t: CNPJ,
                    ),
                ]
            ),
        )
        resultado = caso.execute(["HASH11"], REFERENCIA)[0]
        assert resultado.erro is None
        assert resultado.nome is None
        assert resultado.cnpj is None
        colunas = montar_linhas({"HASH11": resultado})[0]
        assert colunas[1] == "N/A"
        assert colunas[35] == "N/A"

    def test_data_do_preco_prevalece_sobre_data_cvm(self):
        from flowscope.domain.fii import PrecoObservacao
        from flowscope.infrastructure.fii.cvm_fund_data_provider import (
            CvmRegistroFundDataProvider,
        )

        class _Mercado:
            def preco_fechamento(self, ticker, reference_date):
                return PrecoObservacao(
                    preco=Decimal("10"), data_preco=date(2026, 12, 1), fonte="B3"
                )

        provider = _provider().obter("HASH11", REFERENCIA)
        campos = dict(provider)
        campos[CAMPO_DATA_REFERENCIA] = CampoFundamental(
            date(2026, 10, 31), "CVM"
        )
        caso = FundamentalAnalysisUseCase(
            _RepoFundamental(),
            mercado=_Mercado(),
            fundamental_provider=_Fonte(campos),
        )
        resultado = caso.execute(["HASH11"], REFERENCIA)[0]
        assert resultado.data_referencia == date(2026, 12, 1)
