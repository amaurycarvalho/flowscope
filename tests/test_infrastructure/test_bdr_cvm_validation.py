from datetime import date

from flowscope.domain.cvm import CompanhiaEstrangeiraCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.companhias_estrangeiras import (
    CvmCompanhiaEstrangeiraSource,
    parse_cad_cia_estrang,
)
from flowscope.infrastructure.cvm.datasets import CvmDatasetDownloader
from flowscope.infrastructure.fii.bdr_classification import BdrClassifier

_CSV = (
    "CNPJ_Companhia;DENOM_SOCIAL;PAIS_ORIGEM;SETOR_ATIVIDADE;SITUACAO;AUDITOR;Versao\n"
    "33.010.451/0001-80;AURA 360 LIMITED;EUA;Tecnologia;ATIVA;DELOITTE;2\n"
    "33.010.451/0001-80;AURA 360;EUA;Tecnologia;ATIVA;;1\n"
    "12.345.678/0001-90;G2D LIMITED;REINO UNIDO;Tecnologia;ATIVA;KPMG;1\n"
)

_CSV_REAL = (
    "CNPJ;DENOM_SOCIAL;DENOM_COMERC;PAIS_ORIGEM;SIT;SETOR_ATIV;AUDITOR\n"
    "33.010.451/0001-80;AURA 360 LIMITED;AURA 360;EUA;"
    "FASE OPERACIONAL;Tecnologia;DELOITTE\n"
)


def _source(tmp_path, csv=_CSV):
    downloader = CvmDatasetDownloader(
        base_url="https://example.invalid",
        arquivo=lambda _ano: "cad_cia_estrang.csv",
        dataset="cad_cia_estrang",
        cache_dir=tmp_path,
        fetch=lambda _ano: csv.encode("latin1"),
        zipado=False,
    )
    return CvmCompanhiaEstrangeiraSource(downloader=downloader)


class _FundosB3:
    def __init__(self, dados=None, erro=False):
        self._dados = dados or {}
        self._erro = erro

    def obter_empresa_listada(self, ticker):
        if self._erro:
            raise RuntimeError("B3 indisponível")
        return self._dados.get(ticker)


class TestCadastroCiaEstrang:
    def test_parse_indexa_por_cnpj_e_escolhe_maior_versao(self):
        indice = parse_cad_cia_estrang(_CSV.encode("latin1"))
        assert set(indice) == {"33010451000180", "12345678000190"}
        aura = indice["33010451000180"]
        assert aura.nome == "AURA 360 LIMITED"
        assert aura.pais_origem == "EUA"
        assert aura.setor == "Tecnologia"
        assert aura.situacao_cadastral == "ATIVA"
        assert aura.auditor == "DELOITTE"

    def test_normaliza_cnpj(self):
        assert normalizar_cnpj("33.010.451/0001-80") == "33010451000180"

    def test_fonte_consulta_por_cnpj(self, tmp_path):
        fonte = _source(tmp_path)
        companhia = fonte.get("33.010.451/0001-80", date(2026, 12, 18))
        assert isinstance(companhia, CompanhiaEstrangeiraCvm)
        assert companhia.pais_origem == "EUA"
        assert fonte.tem_registro("12345678000190") is True
        assert fonte.get("00000000000000") is None

    def test_falha_da_fonte_e_tolerada(self, tmp_path):
        class _Falha:
            def baixar_ano(self, ano):
                raise OSError("arquivo ausente")

        fonte = CvmCompanhiaEstrangeiraSource(downloader=_Falha())
        assert fonte.get("33010451000180") is None


class TestValidacaoBdr:
    def test_aura33_confirmado_por_b3_e_cvm(self, tmp_path):
        fundos = _FundosB3(
            {
                "AURA33": {
                    "typeBDR": "DR2",
                    "cnpj": "33.010.451/0001-80",
                    "disponivel": True,
                    "encontrado": True,
                }
            }
        )
        classificador = BdrClassifier(fundos, _source(tmp_path))
        resultado = classificador.classificar("AURA33")
        assert resultado.validado is True
        assert resultado.fonte == "b3"

    def test_g2di33_confirmado_por_type_bdr(self, tmp_path):
        fundos = _FundosB3(
            {"G2DI33": {"typeBDR": "DRE", "cnpj": None, "encontrado": True}}
        )
        resultado = BdrClassifier(fundos, _source(tmp_path)).classificar("G2DI33")
        assert resultado.validado is True

    def test_jbss32_confirmado_pela_cvm(self, tmp_path):
        fundos = _FundosB3(
            {
                "JBSS32": {
                    "typeBDR": None,
                    "cnpj": "12.345.678/0001-90",
                    "encontrado": True,
                }
            }
        )
        resultado = BdrClassifier(fundos, _source(tmp_path)).classificar("JBSS32")
        assert resultado.validado is True
        assert resultado.fonte == "cvm"

    def test_derivativo_identificado_como_nao_bdr(self, tmp_path):
        fundos = _FundosB3(
            {
                "DAPK35": {
                    "segmento": "Financeiro",
                    "isin": "BRBMEF123456",
                    "encontrado": True,
                }
            }
        )
        resultado = BdrClassifier(fundos, _source(tmp_path)).classificar("DAPK35")
        assert resultado.validado is False
        assert resultado.derivativo is True

    def test_falha_das_fontes_retorna_inconclusivo(self, tmp_path):
        classificador = BdrClassifier(_FundosB3(erro=True), None)
        resultado = classificador.classificar("EXXO34")
        assert resultado.validado is None
        assert resultado.inconclusivo is True

    def test_falha_da_cvm_nao_quebra_validacao(self, tmp_path):
        class _CvmFalha:
            def get(self, cnpj):
                raise RuntimeError("CVM fora do ar")

        fundos = _FundosB3(
            {"JBSS32": {"cnpj": "12.345.678/0001-90", "encontrado": True}}
        )
        resultado = BdrClassifier(fundos, _CvmFalha()).classificar("JBSS32")
        assert resultado.validado is None


class TestLayoutAtualCiaEstrang:
    def test_le_colunas_atuais_sit_e_setor_atividade(self):
        indice = parse_cad_cia_estrang(_CSV_REAL.encode("latin1"))
        companhia = indice["33010451000180"]
        assert companhia.nome == "AURA 360 LIMITED"
        assert companhia.pais_origem == "EUA"
        assert companhia.situacao_cadastral == "FASE OPERACIONAL"
        assert companhia.setor == "Tecnologia"
        assert companhia.auditor == "DELOITTE"
