import io
import zipfile
from datetime import date, timedelta
from decimal import Decimal

import requests

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.registro_fundo import (
    CvmRegistroFundoRepository,
    parse_registro_classe,
    parse_registro_fundo,
)

_CLASSE = (
    "CNPJ_Classe;CNPJ_Fundo;Nome_Classe;Tipo_Classe;Situacao_Classe\n"
    "41.256.573/0001-68;11.111.111/0001-11;BITH ETF;FIIM;EM FUNCIONAMENTO NORMAL\n"
    "99.999.999/0001-99;22.222.222/0001-22;FII TESTE;FII;ATIVA\n"
    "88.888.888/0001-88;33.333.333/0001-33;CANCELADO;FIIM;CANCELADA\n"
)
_FUNDO = (
    "CNPJ_Fundo;Nome_Fundo;Patrimonio_Liquido;Data_Patrimonio_Liquido;"
    "Nome_Administrador;CNPJ_Administrador;Nome_Gestor;CNPJ_Gestor;"
    "Situacao_Fundo\n"
    "11.111.111/0001-11;BITCOIN FUNDO;1234567.89;2026-10-31;"
    "ADMIN X;12.345.678/0001-90;GESTOR Y;98.765.432/0001-10;ATIVO\n"
)


def _zip(csvs: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as arquivo:
        for nome, conteudo in csvs.items():
            arquivo.writestr(nome, conteudo.encode("latin1"))
    return buffer.getvalue()


def _downloader(tmp_path, csvs=None, contador=None):
    from flowscope.infrastructure.cvm.datasets import CvmDatasetDownloader

    payload = _zip(
        csvs
        or {
            "registro_classe.csv": _CLASSE,
            "registro_fundo.csv": _FUNDO,
        }
    )

    def fetch(ano):
        if contador is not None:
            contador.append(ano)
        return payload

    return CvmDatasetDownloader(
        base_url="https://example.invalid",
        arquivo=lambda _ano: "registro_fundo_classe.zip",
        dataset="registro_fundo_classe",
        cache_dir=tmp_path,
        fetch=fetch,
    )


class TestParseRegistroFundo:
    def test_indexa_por_cnpj_normalizado_e_combina_fundo(self):
        indice = parse_registro_fundo(
            {
                "registro_classe.csv": _CLASSE.encode("latin1"),
                "registro_fundo.csv": _FUNDO.encode("latin1"),
            }
        )
        classe = indice["41256573000168"]
        assert classe.cnpj_classe == "41256573000168"
        assert classe.nome == "BITH ETF"
        assert classe.nome_fundo == "BITCOIN FUNDO"
        assert classe.tipo_classe == "FIIM"
        assert classe.administrador == "ADMIN X"
        assert classe.cnpj_administrador == "12345678000190"
        assert classe.gestor == "GESTOR Y"
        assert classe.patrimonio_liquido == Decimal("1234567.89")
        assert classe.data_patrimonio == date(2026, 10, 31)
        assert classe.ativo is True

    def test_classe_cancelada_demarcada_inativa(self):
        indice = parse_registro_fundo({"registro_classe.csv": _CLASSE.encode("latin1")})
        assert indice["88888888000188"].ativo is False

    def test_parse_registro_classe_sem_fundo(self):
        indice = parse_registro_classe(_CLASSE.encode("latin1"))
        assert indice["99999999000199"].tipo_classe == "FII"
        assert indice["99999999000199"].ativo is True

    def test_normaliza_cnpj_com_pontuacao(self):
        assert normalizar_cnpj("41.256.573/0001-68") == "41256573000168"


class TestRepository:
    def test_leitura_do_zip(self, tmp_path):
        repo = CvmRegistroFundoRepository(downloader=_downloader(tmp_path))
        classe = repo.get("41.256.573/0001-68", date(2026, 12, 18))
        assert isinstance(classe, RegistroClasseCvm)
        assert classe.tipo_classe == "FIIM"

    def test_indice_memorizado_por_digest(self, tmp_path):
        contador = []
        repo = CvmRegistroFundoRepository(
            downloader=_downloader(tmp_path, contador=contador)
        )
        repo.get("41256573000168")
        repo.get("99999999000199")
        assert len(contador) == 1

    def test_falha_de_aquisicao_e_tolerada(self, tmp_path):
        class _Falha:
            def baixar_ano(self, ano):
                raise requests.ConnectionError("fora do ar")

        repo = CvmRegistroFundoRepository(downloader=_Falha())
        assert repo.get("41256573000168") is None

    def test_arquivo_invalido_retorna_ausencia(self, tmp_path):
        from flowscope.infrastructure.cvm.datasets import CvmDatasetDownloader

        downloader = CvmDatasetDownloader(
            base_url="https://example.invalid",
            arquivo=lambda _ano: "registro_fundo_classe.zip",
            dataset="registro_fundo_classe",
            cache_dir=tmp_path,
            fetch=lambda _ano: b"nao-e-zip",
        )
        repo = CvmRegistroFundoRepository(downloader=downloader)
        assert repo.get("41256573000168") is None


class TestLayoutAtualCvm:
    def test_junta_classe_e_fundo_por_id_e_tipo_descritivo(self, tmp_path):
        classe = (
            "ID_Registro_Fundo;ID_Registro_Classe;CNPJ_Classe;Codigo_CVM;"
            "Data_Registro;Data_Constituicao;Data_Inicio;Tipo_Classe;"
            "Denominacao_Social;Situacao;Data_Inicio_Situacao;Patrimonio_Liquido;"
            "Data_Patrimonio_Liquido;CNPJ_Auditor;Auditor\n"
            "8071;36567;41256573000168;1015;2025-06-23;2025-06-23;2025-06-23;"
            "Classes de Cotas de Fundos FIIM;HASHDEX BITCOIN;"
            "Em Funcionamento Normal;2025-06-23;976769528.33;2026-12-15;"
            "57755217000129;KPMG AUDITORES\n"
        )
        fundo = (
            "ID_Registro_Fundo;CNPJ_Fundo;Codigo_CVM;Data_Registro;"
            "Data_Constituicao;Tipo_Fundo;Denominacao_Social;Situacao;"
            "Patrimonio_Liquido;Data_Patrimonio_Liquido;CNPJ_Administrador;"
            "Administrador;CPF_CNPJ_Gestor;Gestor\n"
            "8071;41256573000168;531;2021-07-05;2021-07-05;FIIM;"
            "HASHDEX BITCOIN;Em Funcionamento Normal;1776836045.29;2025-06-23;"
            "27652684000162;GENIAL INVESTIMENTOS;30056796000165;"
            "HASHDEX GESTORA DE RECURSOS\n"
        )
        indice = parse_registro_fundo(
            {
                "registro_classe.csv": classe.encode("latin1"),
                "registro_fundo.csv": fundo.encode("latin1"),
            }
        )
        registro = indice["41256573000168"]
        assert registro.ativo is True
        assert registro.tipo_classe == "Classes de Cotas de Fundos FIIM"
        assert registro.nome == "HASHDEX BITCOIN"
        assert registro.administrador == "GENIAL INVESTIMENTOS"
        assert registro.gestor == "HASHDEX GESTORA DE RECURSOS"
        assert registro.patrimonio_liquido == Decimal("976769528.33")
        assert registro.data_patrimonio == date(2026, 12, 15)
        repo = CvmRegistroFundoRepository(
            downloader=_downloader(
                tmp_path,
                {"registro_classe.csv": classe, "registro_fundo.csv": fundo},
            )
        )
        encontrado = repo.get("41.256.573/0001-68", date(2026, 12, 18))
        assert encontrado is not None
        assert encontrado.tipo_classe == "Classes de Cotas de Fundos FIIM"
        assert encontrado.administrador == "GENIAL INVESTIMENTOS"
        assert encontrado.gestor == "HASHDEX GESTORA DE RECURSOS"
