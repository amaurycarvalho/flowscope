from datetime import date
from decimal import Decimal

from flowscope.application.fundamental.linhas import montar_linhas
from flowscope.domain.bdr import AvisoBdr, DadosBdr
from flowscope.domain.cvm import CompanhiaEstrangeiraCvm
from flowscope.domain.fii import TipoAtivo, classificar_ticker
from flowscope.infrastructure.b3.bdr.provider import BdrDividendProvider

REFERENCIA = date(2026, 12, 18)
_CNPJ = "33010451000180"

_TEXTO = (
    "O Banco B3 S.A. , na qualidade de depositário e emissor do Programa "
    "de BDR Nível I da Aura 360 Limited , código ISIN BRAURABDR001, "
    "informa o pagamento de Dividendos, valor prévio de R$ 0,50 por BDR, "
    "aos titulares de BDRs em 10/11/2025."
)


class _Cliente:
    def coletar_noticias(self, agencia, palavra, inicio, fim):
        return [
            {
                "idNoticia": 1,
                "titulo": "AURA 360 (AURA) - Aviso aos Acionistas",
                "dataPublicacao": "10/11/2025",
            }
        ]

    def obter_pdf_de_aviso(self, id_noticia, data_noticia):
        return b"pdf"


class _Fundos:
    def __init__(self, cnpj=_CNPJ, erro=False):
        self._cnpj = cnpj
        self._erro = erro

    def obter_cnpj_listada(self, ticker):
        if self._erro:
            raise RuntimeError("B3 indisponível")
        return self._cnpj


class _Cvm:
    def __init__(self, companhia=None, erro=False):
        self._companhia = companhia
        self._erro = erro
        self.consultas = []

    def get(self, cnpj, reference_date=None):
        self.consultas.append(cnpj)
        if self._erro:
            raise RuntimeError("CVM indisponível")
        return self._companhia


def _companhia():
    return CompanhiaEstrangeiraCvm(
        cnpj=_CNPJ,
        nome="AURA 360 LIMITED",
        pais_origem="EUA",
        setor="Tecnologia",
        situacao_cadastral="ATIVA",
        auditor="DELOITTE",
    )


def _provider(cvm, fundos=None):
    return BdrDividendProvider(
        client=_Cliente(),
        cache_dir="/tmp/bdr-enrichment-test",
        extractor=lambda _d: _TEXTO,
        fund_repository=fundos or _Fundos(),
        cvm_source=cvm,
    )


class TestEnriquecimentoCvmBdr:
    def test_enriquece_identidade_sem_remover_avisos(self, tmp_path):
        cvm = _Cvm(_companhia())
        provider = BdrDividendProvider(
            client=_Cliente(),
            cache_dir=tmp_path,
            extractor=lambda _d: _TEXTO,
            fund_repository=_Fundos(),
            cvm_source=cvm,
        )
        dados = provider.obter_dados_bdr("AURA33", REFERENCIA)
        assert dados is not None
        assert dados.cnpj == _CNPJ
        assert dados.razao_social == "AURA 360 LIMITED"
        assert dados.pais_origem == "EUA"
        assert dados.setor == "Tecnologia"
        assert dados.situacao_cadastral == "ATIVA"
        assert dados.auditor == "DELOITTE"
        assert dados.nome_depositario == "Banco B3 S.A."
        assert dados.nome_empresa == "Aura 360 Limited"
        assert dados.isin == "BRAURABDR001"
        assert cvm.consultas == [_CNPJ]

    def test_falha_cvm_preserva_identidade_dos_avisos(self, tmp_path):
        provider = BdrDividendProvider(
            client=_Cliente(),
            cache_dir=tmp_path,
            extractor=lambda _d: _TEXTO,
            fund_repository=_Fundos(),
            cvm_source=_Cvm(erro=True),
        )
        dados = provider.obter_dados_bdr("AURA33", REFERENCIA)
        assert dados is not None
        assert dados.nome_depositario == "Banco B3 S.A."
        assert dados.nome_empresa == "Aura 360 Limited"
        assert dados.isin == "BRAURABDR001"
        assert dados.pais_origem is None
        assert dados.setor is None

    def test_falha_b3_nao_impede_avisos(self, tmp_path):
        provider = BdrDividendProvider(
            client=_Cliente(),
            cache_dir=tmp_path,
            extractor=lambda _d: _TEXTO,
            fund_repository=_Fundos(erro=True),
            cvm_source=_Cvm(_companhia()),
        )
        dados = provider.obter_dados_bdr("AURA33", REFERENCIA)
        assert dados is not None
        assert dados.nome_depositario == "Banco B3 S.A."
        assert dados.cnpj is None


class TestLinhaBdrEnriquecido:
    def test_linha_exibe_depositario_empresa_isin_e_dados_cvm(self):
        from flowscope.application.fundamental_ports import CampoFundamental
        from flowscope.domain.fii import AnaliseFundamental, UltimoDividendo
        from flowscope.domain.fii.dividends import TendenciaDividendo

        analise = AnaliseFundamental(
            ticker="AURA33",
            nome="AURA 360 LIMITED",
            classificacao=classificar_ticker("AURA33"),
            ultimo_dividendo=UltimoDividendo(
                data_com=None,
                valor=None,
                valor_anterior=None,
                tendencia=TendenciaDividendo.N_A,
            ),
            dividendos_12m_por_cota=None,
            metricas=None,
            cnpj=_CNPJ,
            nome_depositario="Banco B3 S.A.",
            nome_empresa_bdr="Aura 360 Limited",
            isin="BRAURABDR001",
            pais_origem="EUA",
            setor="Tecnologia",
            situacao_cadastral="ATIVA",
            auditor="DELOITTE",
        )
        colunas = montar_linhas({"AURA33": analise})[0]
        texto = colunas[35]
        assert "CNPJ 33.010.451/0001-80" in texto
        assert "País de origem EUA" in texto
        assert "Setor Tecnologia" in texto
        assert "Situação cadastral ATIVA" in texto
        assert "Auditor DELOITTE" in texto
        assert "Depositário Banco B3 S.A." in texto
        assert "Empresa Aura 360 Limited" in texto
        assert "ISIN BRAURABDR001" in texto


class TestAnaliseBdrEnriquecido:
    def _analise(self):
        from flowscope.application.fundamental_analysis import (
            FundamentalAnalysisUseCase,
        )
        from flowscope.domain.bdr import DadosBdr

        class _Repo:
            def obter_nome(self, ticker):
                return None

            def obter_proventos(self, ticker, reference_date):
                return []

            def obter_patrimonio(self, ticker, reference_date):
                return None

        class _Bdr:
            def obter_dados_bdr(self, ticker, reference_date):
                return DadosBdr(
                    nome_depositario="Banco B3 S.A.",
                    nome_empresa="Aura 360 Limited",
                    isin="BRAURABDR001",
                    cnpj=_CNPJ,
                    razao_social="AURA 360 LIMITED",
                    pais_origem="EUA",
                    setor="Tecnologia",
                    situacao_cadastral="ATIVA",
                    auditor="DELOITTE",
                )

        caso = FundamentalAnalysisUseCase(
            _Repo(),
            bdr_provider=_Bdr(),
            resolver_classificacao_bdr=lambda _t: True,
        )
        return caso.execute(["AURA33"], REFERENCIA)[0]

    def test_analise_expoe_campos_cvm_e_avisos(self):
        analise = self._analise()
        assert analise.classificacao.tipo is TipoAtivo.BDR
        assert analise.cnpj == _CNPJ
        assert analise.razao_social == "AURA 360 LIMITED"
        assert analise.pais_origem == "EUA"
        assert analise.bdr_setor == "Tecnologia"
        assert analise.situacao_cadastral == "ATIVA"
        assert analise.auditor == "DELOITTE"
        assert analise.nome_depositario == "Banco B3 S.A."
        assert analise.nome_empresa_bdr == "Aura 360 Limited"
        assert analise.isin == "BRAURABDR001"
        colunas = montar_linhas({"AURA33": analise})[0]
        assert "País de origem EUA" in colunas[35]
        assert "Depositário Banco B3 S.A." in colunas[35]
        assert "ISIN BRAURABDR001" in colunas[35]
