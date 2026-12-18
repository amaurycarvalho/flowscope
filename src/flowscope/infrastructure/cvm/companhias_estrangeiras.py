"""Cadastro CVM de companhias estrangeiras (``cad_cia_estrang.csv``).

O CSV público da CVM é baixado pelo ``CvmDatasetDownloader`` e indexado por
CNPJ normalizado, expondo nome/razão social, país de origem, setor, situação
cadastral e auditor usados na validação e no enriquecimento de BDRs.
"""

import csv
import io
import logging
import unicodedata
from collections.abc import Mapping
from datetime import date, datetime, timezone

from flowscope.domain.cvm import CompanhiaEstrangeiraCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.datasets import CvmDatasetDownloader

logger = logging.getLogger("flowscope")

#: Diretório oficial do cadastro de companhias estrangeiras da CVM.
CIA_ESTRANG_URL = "https://dados.cvm.gov.br/dados/CIA_ESTRANG/CAD/DADOS"

#: Nome do CSV do cadastro de companhias estrangeiras.
ARQUIVO_CAD_ESTRANG = "cad_cia_estrang.csv"

#: Versão do parser, usada para invalidar caches normalizados.
PARSER_VERSION = "cvm-cia-estrang-v1"

_ALIASES_CNPJ = ("CNPJ_Companhia", "CNPJ_CIA", "CNPJ", "CNPJ_Emissor")
_ALIASES_NOME = (
    "DENOM_SOCIAL",
    "Nome_Empresarial",
    "Razao_Social",
    "Nome_Companhia",
    "Nome",
    "Denom_Social",
)
_ALIASES_PAIS = (
    "PAIS_ORIGEM",
    "Pais_Origem",
    "Pais",
    "Pais_Domicilio",
    "Pais_Sede",
    "Country",
)
_ALIASES_SETOR = (
    "SETOR_ATIVIDADE",
    "SETOR_ATIV",
    "Setor_Atividade",
    "Setor",
    "Segmento",
    "Sector",
)
_ALIASES_SITUACAO = (
    "SITUACAO",
    "SIT",
    "Situacao",
    "Situacao_Cadastral",
    "Situacao_Registro",
    "Status",
)
_ALIASES_AUDITOR = (
    "AUDITOR",
    "Auditor",
    "Nome_Auditor",
    "Auditor_Independente",
    "Auditor_Responsavel",
)
_ALIASES_VERSAO = ("Versao", "VERSAO", "Nu_Versao", "Data_Referencia")


def _normalizar_nome(valor: str) -> str:
    """Normaliza o nome de uma coluna para comparação sem acentos/caixa."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", valor)
        if unicodedata.category(caractere) != "Mn"
    )
    return sem_acento.strip().lower()


def _linha_ci(linha: Mapping[str, object]) -> dict[str, object]:
    """Indexa uma linha do CSV por nomes de coluna normalizados."""
    return {_normalizar_nome(str(chave)): valor for chave, valor in linha.items()}


def _texto(linha: Mapping[str, object], aliases: tuple[str, ...]) -> str | None:
    """Retorna o primeiro valor textual não vazio entre os aliases."""
    for alias in aliases:
        valor = linha.get(_normalizar_nome(alias))
        if valor is None:
            continue
        texto = str(valor).strip()
        if texto:
            return texto
    return None


def _linhas(conteudo: bytes) -> list[dict[str, object]]:
    """Lê o CSV da CVM (latin1, delimitador ``;``) como linhas normalizadas."""
    texto = conteudo.decode("latin1", errors="replace")
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
    if leitor.fieldnames is None:
        return []
    return [
        _linha_ci(linha)
        for linha in leitor
        if any(str(valor or "").strip() for valor in linha.values())
    ]


def _companhia_de(linha: Mapping[str, object], cnpj: str) -> CompanhiaEstrangeiraCvm:
    """Monta o modelo da companhia estrangeira a partir de uma linha."""
    return CompanhiaEstrangeiraCvm(
        cnpj=cnpj,
        nome=_texto(linha, _ALIASES_NOME),
        pais_origem=_texto(linha, _ALIASES_PAIS),
        setor=_texto(linha, _ALIASES_SETOR),
        situacao_cadastral=_texto(linha, _ALIASES_SITUACAO),
        auditor=_texto(linha, _ALIASES_AUDITOR),
    )


def _versao(linha: Mapping[str, object]) -> str:
    """Retorna a versão/data de referência textual da linha, ou vazio."""
    return _texto(linha, _ALIASES_VERSAO) or ""


def parse_cad_cia_estrang(
    conteudo: bytes,
) -> dict[str, CompanhiaEstrangeiraCvm]:
    """Indexa companhias estrangeiras por CNPJ normalizado.

    Quando há múltiplas linhas para o mesmo CNPJ, mantém a de maior
    versão/data de referência e completa campos vazios com linhas anteriores.
    """
    indice: dict[str, CompanhiaEstrangeiraCvm] = {}
    versoes: dict[str, str] = {}
    for linha in _linhas(conteudo):
        cnpj = normalizar_cnpj(_texto(linha, _ALIASES_CNPJ))
        if not cnpj:
            continue
        atual = indice.get(cnpj)
        candidata = _companhia_de(linha, cnpj)
        versao = _versao(linha)
        if atual is None:
            indice[cnpj] = candidata
            versoes[cnpj] = versao
            continue
        if versao >= versoes.get(cnpj, ""):
            indice[cnpj] = _completar(candidata, atual)
            versoes[cnpj] = versao
        else:
            indice[cnpj] = _completar(atual, candidata)
    return indice


def _completar(
    preferida: CompanhiaEstrangeiraCvm, anterior: CompanhiaEstrangeiraCvm
) -> CompanhiaEstrangeiraCvm:
    """Preenche campos vazios da linha preferida com a linha anterior."""
    return CompanhiaEstrangeiraCvm(
        cnpj=preferida.cnpj,
        nome=preferida.nome or anterior.nome,
        pais_origem=preferida.pais_origem or anterior.pais_origem,
        setor=preferida.setor or anterior.setor,
        situacao_cadastral=(
            preferida.situacao_cadastral or anterior.situacao_cadastral
        ),
        auditor=preferida.auditor or anterior.auditor,
    )


def _extrair_csvs(
    downloader: CvmDatasetDownloader, data: bytes, ano: int
) -> dict[str, bytes]:
    """Extrai CSVs tolerando downloaders fake com assinatura de um argumento."""
    try:
        return downloader.extrair_csvs(data, ano)
    except TypeError:
        return downloader.extrair_csvs(data)


def _conteudo_alvo(csvs: Mapping[str, bytes]) -> bytes | None:
    """Seleciona o CSV do cadastro de companhias estrangeiras."""
    for nome, conteudo in csvs.items():
        if "cad_cia_estrang" in nome.lower():
            return conteudo
    return next(iter(csvs.values()), None)


class CvmCompanhiaEstrangeiraSource:
    """Fornece companhias estrangeiras do cadastro CVM por CNPJ."""

    def __init__(
        self: "CvmCompanhiaEstrangeiraSource",
        downloader: CvmDatasetDownloader | None = None,
        parser_version: str = PARSER_VERSION,
    ) -> None:
        """Inicializa a fonte com o downloader e a versão do parser."""
        self._downloader = downloader or CvmDatasetDownloader(
            base_url=CIA_ESTRANG_URL,
            arquivo=lambda _ano: ARQUIVO_CAD_ESTRANG,
            dataset="cad_cia_estrang",
            parser_version=parser_version,
            zipado=False,
        )
        self._parser_version = parser_version
        self._indice_cache: dict[str, CompanhiaEstrangeiraCvm] | None = None

    def get(
        self: "CvmCompanhiaEstrangeiraSource",
        cnpj: str,
        reference_date: date | None = None,
    ) -> CompanhiaEstrangeiraCvm | None:
        """Retorna a companhia do CNPJ normalizado, ou ``None`` sem registro."""
        alvo = normalizar_cnpj(cnpj)
        if not alvo:
            return None
        return self._indice(reference_date).get(alvo)

    def obter(
        self: "CvmCompanhiaEstrangeiraSource",
        cnpj: str,
        reference_date: date | None = None,
    ) -> CompanhiaEstrangeiraCvm | None:
        """Alias português de :meth:`get`."""
        return self.get(cnpj, reference_date)

    def get_by_cnpj(
        self: "CvmCompanhiaEstrangeiraSource",
        cnpj: str,
        reference_date: date | None = None,
    ) -> CompanhiaEstrangeiraCvm | None:
        """Alias explícito de :meth:`get`."""
        return self.get(cnpj, reference_date)

    def tem_registro(
        self: "CvmCompanhiaEstrangeiraSource",
        cnpj: str,
        reference_date: date | None = None,
    ) -> bool:
        """Indica se o CNPJ possui registro no cadastro CVM."""
        return self.get(cnpj, reference_date) is not None

    def _indice(
        self: "CvmCompanhiaEstrangeiraSource",
        reference_date: date | None,
    ) -> dict[str, CompanhiaEstrangeiraCvm]:
        """Carrega e parseia o cadastro, memorizando o índice em processo."""
        if self._indice_cache is not None:
            return self._indice_cache
        ano = (reference_date or datetime.now(timezone.utc).date()).year
        try:
            data = self._downloader.baixar_ano(ano)
            csvs = _extrair_csvs(self._downloader, data, ano)
            conteudo = _conteudo_alvo(csvs)
            indice = parse_cad_cia_estrang(conteudo or b"")
        except Exception:  # aquisição tolerante: ausência de dado
            logger.warning(
                "Falha ao carregar cadastro CVM de companhias estrangeiras",
                exc_info=True,
            )
            return {}
        self._indice_cache = indice
        return indice


#: Aliases de compatibilidade para a fonte CVM de companhias estrangeiras.
CvmCiaEstrangeiraSource = CvmCompanhiaEstrangeiraSource
CvmEstrangeirasSource = CvmCompanhiaEstrangeiraSource


__all__ = [
    "ARQUIVO_CAD_ESTRANG",
    "CIA_ESTRANG_URL",
    "PARSER_VERSION",
    "CvmCiaEstrangeiraSource",
    "CvmCompanhiaEstrangeiraSource",
    "CvmEstrangeirasSource",
    "parse_cad_cia_estrang",
]
