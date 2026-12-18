import io
import zipfile
from datetime import date
from decimal import Decimal

from flowscope.application.fundamental_analysis import FundamentalAnalysisUseCase
from flowscope.application.fundamental_fallback import CompositeFundamentalProvider
from flowscope.domain.fii import FonteClassificacao, TipoAtivo
from flowscope.infrastructure.b3.fund_identity_store import JsonFundIdentityStore
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import ResolucaoCandidato
from flowscope.infrastructure.cvm.companhias_estrangeiras import (
    CvmCompanhiaEstrangeiraSource,
)
from flowscope.infrastructure.cvm.datasets import CvmDatasetDownloader
from flowscope.infrastructure.cvm.identity import resolver_identidade
from flowscope.infrastructure.cvm.registro_fundo import (
    CvmRegistroFundoRepository,
)
from flowscope.infrastructure.fii.bdr_classification import BdrClassifier
from flowscope.infrastructure.fii.cvm_fund_data_provider import (
    CvmRegistroFundDataProvider,
)
from flowscope.infrastructure.fii.fund_classification import (
    CvmFundClassificationResolver,
)

REFERENCIA = date(2026, 12, 18)
_CNPJ_ETHE = "41907631000176"
_CNPJ_AURA = "33010451000180"

_CLASSES = (
    "CNPJ_Classe;CNPJ_Fundo;Nome_Classe;Tipo_Classe;Situacao_Classe\n"
    f"41.907.631/0001-76;11.111.111/0001-11;ETHER ETF;FIIM;EM FUNCIONAMENTO NORMAL\n"
)
_FUNDOS = (
    "CNPJ_Fundo;Nome_Fundo;Patrimonio_Liquido;Data_Patrimonio_Liquido;"
    "Nome_Administrador;Nome_Gestor;Situacao_Fundo\n"
    "11.111.111/0001-11;ETHER TRUST;9876543.21;2026-10-31;"
    "ADMIN ETHE;GESTOR ETHE;ATIVO\n"
)
_ESTRANG = (
    "CNPJ_Companhia;DENOM_SOCIAL;PAIS_ORIGEM;SETOR_ATIVIDADE;"
    "SITUACAO;AUDITOR;Versao\n"
    "33.010.451/0001-80;AURA 360 LIMITED;EUA;Tecnologia;ATIVA;DELOITTE;1\n"
)


def _zip(csvs):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as arquivo:
        for nome, conteudo in csvs.items():
            arquivo.writestr(nome, conteudo.encode("latin1"))
    return buffer.getvalue()


class _FundosClient:
    def __init__(self):
        self._candidatos = {
            "ETHE11": ResolucaoCandidato(
                {
                    "id": "fnet",
                    "idMain": "main",
                    "fundName": "ETHER ETF",
                    "tradingName": "41.907.631/0001-76",
                },
                True,
                "ETF-CRIPTO",
            )
        }
        self._empresas = {
            "AURA33": {
                "typeBDR": "DR2",
                "cnpj": "33.010.451/0001-80",
                "encontrado": True,
                "disponivel": True,
            },
            "EXXO34": {
                "encontrado": False,
                "disponivel": True,
            },
        }

    def obter_candidato(self, ticker):
        if ticker in self._candidatos:
            return self._candidatos[ticker]
        return ResolucaoCandidato(None, True)

    def obter_empresa_listada(self, ticker):
        return self._empresas.get(ticker)

    def tipo_fundo(self, ticker):
        resolucao = self._candidatos.get(ticker)
        return resolucao.tipo_fund if resolucao else None


class _BdrClient:
    def __init__(self):
        self._itens = {
            "AURA": [
                {
                    "idNoticia": 1,
                    "titulo": "AURA 360 (AURA33) - Avisos aos Acionistas",
                    "dataPublicacao": "10/11/2026",
                }
            ],
            "EXXO": [
                {
                    "idNoticia": 2,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/11/2026",
                }
            ],
        }

    def coletar_noticias(self, agencia, palavra, inicio, fim):
        return list(self._itens.get(palavra, []))

    def obter_pdf_de_aviso(self, id_noticia, data_noticia):
        return f"pdf-{id_noticia}".encode()


class _RepoFundamental:
    def obter_nome(self, ticker):
        return None

    def obter_proventos(self, ticker, reference_date):
        return []

    def obter_patrimonio(self, ticker, reference_date):
        return None


def _texto_pdf(dados: bytes) -> str:
    if dados == b"pdf-1":
        return (
            "O Banco B3 S.A. , na qualidade de depositário e emissor do "
            "Programa de BDR Nível I da Aura 360 Limited , código ISIN "
            "BRAURABDR001, informa o pagamento de Dividendos, valor prévio "
            "de R$ 0,50 por BDR, aos titulares de BDRs em 10/11/2026."
        )
    return (
        "O Banco B3 S.A. , na qualidade de depositário e emissor do "
        "Programa de BDR Nível I Não Patrocinado da Exxon Mobil Corporation , "
        "código ISIN BREXXOBDR006, informa o pagamento de Dividendos, valor "
        "prévio de R$ 0,455484428 por BDR, aos titulares de BDRs em "
        "10/11/2026."
    )


def _caso(tmp_path):
    fundos_client = _FundosClient()
    fundos_repo = B3FundRepository(
        client=fundos_client,
        identity_store=JsonFundIdentityStore(cache_dir=tmp_path),
    )
    registro_repo = CvmRegistroFundoRepository(
        downloader=CvmDatasetDownloader(
            base_url="https://example.invalid",
            arquivo=lambda _ano: "registro_fundo_classe.zip",
            dataset="registro_fundo_classe",
            cache_dir=tmp_path,
            fetch=lambda _ano: _zip(
                {
                    "registro_classe.csv": _CLASSES,
                    "registro_fundo.csv": _FUNDOS,
                }
            ),
        )
    )
    estrangeiras = CvmCompanhiaEstrangeiraSource(
        downloader=CvmDatasetDownloader(
            base_url="https://example.invalid",
            arquivo=lambda _ano: "cad_cia_estrang.csv",
            dataset="cad_cia_estrang",
            cache_dir=tmp_path,
            fetch=lambda _ano: _ESTRANG.encode("latin1"),
            zipado=False,
        )
    )
    resolver_fundo = CvmFundClassificationResolver(
        registry=registro_repo, fund_repository=fundos_repo
    )
    classificador_bdr = BdrClassifier(
        fund_repository=fundos_repo, cvm_source=estrangeiras
    )
    from flowscope.infrastructure.b3.bdr.provider import BdrDividendProvider

    bdr_provider = BdrDividendProvider(
        client=_BdrClient(),
        cache_dir=tmp_path / "bdr",
        extractor=_texto_pdf,
        fund_repository=fundos_repo,
        cvm_source=estrangeiras,
    )
    provider = CompositeFundamentalProvider(
        [
            CvmRegistroFundDataProvider(
                repository=registro_repo,
                resolver=lambda ticker: resolver_identidade(ticker, fundos_repo),
            )
        ]
    )
    return FundamentalAnalysisUseCase(
        _RepoFundamental(),
        fundamental_provider=provider,
        resolver_classificacao_fundo=resolver_fundo,
        resolver_classificacao_bdr=classificador_bdr,
        bdr_provider=bdr_provider,
    )


class TestIntegracaoEtfBdrCvm:
    def test_etf_de_cripto_resolvido_por_b3_cvm(self, tmp_path):
        caso = _caso(tmp_path)
        resultado = caso.execute(["ETHE11"], REFERENCIA)[0]
        assert resultado.erro is None
        assert resultado.classificacao.tipo is TipoAtivo.ETF
        assert resultado.classificacao.fonte is FonteClassificacao.CVM
        assert resultado.nome == "ETHER ETF"
        assert resultado.cnpj == _CNPJ_ETHE
        assert resultado.nome_administrador == "ADMIN ETHE"
        assert resultado.nome_gestor == "GESTOR ETHE"
        assert resultado.patrimonio == Decimal("9876543.21")
        assert resultado.data_referencia == date(2026, 10, 31)

    def test_bdr_registrado_enriquecido_pela_cvm(self, tmp_path):
        caso = _caso(tmp_path)
        resultado = caso.execute(["AURA33"], REFERENCIA)[0]
        assert resultado.erro is None
        assert resultado.classificacao.tipo is TipoAtivo.BDR
        assert resultado.classificacao.fonte is FonteClassificacao.VALIDADA
        assert resultado.cnpj == _CNPJ_AURA
        assert resultado.razao_social == "AURA 360 LIMITED"
        assert resultado.pais_origem == "EUA"
        assert resultado.setor == "Tecnologia"
        assert resultado.situacao_cadastral == "ATIVA"
        assert resultado.auditor == "DELOITTE"
        assert resultado.nome_depositario == "Banco B3 S.A."
        assert resultado.nome_empresa_bdr == "Aura 360 Limited"
        assert resultado.isin == "BRAURABDR001"
        assert resultado.ultimo_dividendo.valor == Decimal("0.50")

    def test_bdr_nao_patrocinado_sem_fonte_cvm(self, tmp_path):
        caso = _caso(tmp_path)
        resultado = caso.execute(["EXXO34"], REFERENCIA)[0]
        assert resultado.erro is None
        assert resultado.classificacao.tipo is TipoAtivo.BDR
        assert resultado.classificacao.fonte is FonteClassificacao.HEURISTICA
        assert resultado.nome_depositario == "Banco B3 S.A."
        assert resultado.nome_empresa_bdr == "Exxon Mobil Corporation"
        assert resultado.isin == "BREXXOBDR006"
        assert resultado.cnpj is None
        assert resultado.pais_origem is None
        assert resultado.setor is None
        assert resultado.situacao_cadastral is None
        assert resultado.auditor is None
        assert resultado.ultimo_dividendo.valor == Decimal("0.455484428")
