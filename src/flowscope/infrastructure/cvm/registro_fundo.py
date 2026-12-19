"""Registro de fundos e classes da CVM (``registro_fundo_classe.zip``).

O arquivo é um snapshot corrente com CSVs ``registro_classe.csv`` e
``registro_fundo.csv``. As classes são indexadas pelo ``CNPJ_Classe``
normalizado e combinadas com o fundo correspondente; o download usa
``CvmDatasetDownloader`` com cache e revalidação condicional.
"""

import logging
from datetime import date, datetime, timezone

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.datasets import (
    CvmDatasetDownloader,
    hash_sha256,
)

logger = logging.getLogger("flowscope")

#: Diretório oficial do registro de fundos e classes da CVM.
from flowscope.infrastructure.cvm.registro_fundo_layout import (
    parse_registro_classe,
    parse_registro_fundo,
)
from flowscope.infrastructure.cvm.registro_fundo_lookup import (
    _classe_com_fundo,
)

REGISTRO_FUNDO_URL = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS"

#: Nome do arquivo ZIP do registro de fundos e classes.
REGISTRO_FUNDO_ARQUIVO = "registro_fundo_classe.zip"

#: Versão do parser/aquisição do registro de fundos.
PARSER_VERSION = "cvm-registro-fundo-v1"

def _extrair_csvs(
    downloader: CvmDatasetDownloader, data: bytes, ano: int
) -> dict[str, bytes]:
    """Extrai CSVs tolerando downloaders fake com assinatura de um argumento."""
    try:
        return downloader.extrair_csvs(data, ano)
    except TypeError:
        return downloader.extrair_csvs(data)

class CvmRegistroFundoRepository:
    """Fornece classes do registro CVM indexadas por CNPJ normalizado."""

    def __init__(
        self: "CvmRegistroFundoRepository",
        downloader: CvmDatasetDownloader | None = None,
        parser_version: str = PARSER_VERSION,
    ) -> None:
        """Inicializa o repositório com o downloader e a versão do parser."""
        self._downloader = downloader or CvmDatasetDownloader(
            base_url=REGISTRO_FUNDO_URL,
            arquivo=lambda _ano: REGISTRO_FUNDO_ARQUIVO,
            dataset="registro_fundo_classe",
            parser_version=parser_version,
        )
        self._parser_version = parser_version
        self._indice_cache: dict[str, RegistroClasseCvm] | None = None
        self._digest_cache: str | None = None
        self._csvs_cache: dict[str, bytes] | None = None
        self._registros_cache: dict[str, RegistroClasseCvm | None] = {}

    def get(
        self: "CvmRegistroFundoRepository",
        cnpj: str,
        reference_date: date | None = None,
    ) -> RegistroClasseCvm | None:
        """Retorna a classe do CNPJ normalizado, ou ``None`` quando ausente."""
        alvo = normalizar_cnpj(cnpj)
        if not alvo:
            return None
        try:
            csvs = self._csvs(reference_date)
            if alvo not in self._registros_cache:
                self._registros_cache[alvo] = _classe_com_fundo(
                    csvs.get("registro_classe"),
                    csvs.get("registro_fundo"),
                    alvo,
                )
            return self._registros_cache[alvo]
        except Exception:  # aquisição tolerante: ausência de dado
            logger.warning(
                "Falha ao consultar registro de fundos CVM", exc_info=True
            )
            self._registros_cache[alvo] = None
            return None

    def obter(
        self: "CvmRegistroFundoRepository",
        cnpj: str,
        reference_date: date | None = None,
    ) -> RegistroClasseCvm | None:
        """Alias português de :meth:`get`."""
        return self.get(cnpj, reference_date)

    def get_by_cnpj(
        self: "CvmRegistroFundoRepository",
        cnpj: str,
        reference_date: date | None = None,
    ) -> RegistroClasseCvm | None:
        """Alias explícito de :meth:`get`."""
        return self.get(cnpj, reference_date)

    def indice(
        self: "CvmRegistroFundoRepository",
        reference_date: date | None = None,
    ) -> dict[str, RegistroClasseCvm]:
        """Retorna uma cópia do índice de classes por CNPJ normalizado."""
        return dict(self._indice(reference_date))

    def _csvs(
        self: "CvmRegistroFundoRepository",
        reference_date: date | None,
    ) -> dict[str, bytes]:
        """Baixa, extrai e memoriza os CSVs do snapshot corrente."""
        ano = (reference_date or datetime.now(timezone.utc).date()).year
        data = self._downloader.baixar_ano(ano)
        digest = hash_sha256(data)
        if self._csvs_cache is not None and self._digest_cache == digest:
            return self._csvs_cache
        extraidos = _extrair_csvs(self._downloader, data, ano)
        csvs: dict[str, bytes] = {}
        for nome, conteudo in extraidos.items():
            if "registro_classe" in nome.lower():
                csvs["registro_classe"] = conteudo
            elif "registro_fundo" in nome.lower():
                csvs["registro_fundo"] = conteudo
        self._csvs_cache = csvs
        self._indice_cache = None
        self._registros_cache = {}
        self._digest_cache = digest
        return csvs

    def _indice(
        self: "CvmRegistroFundoRepository",
        reference_date: date | None,
    ) -> dict[str, RegistroClasseCvm]:
        """Carrega, parseia e memoriza o índice completo do snapshot."""
        try:
            csvs = self._csvs(reference_date)
            if self._indice_cache is not None:
                return self._indice_cache
            indice = parse_registro_fundo(csvs)
        except Exception:  # aquisição tolerante: ausência de dado
            logger.warning(
                "Falha ao carregar registro de fundos CVM", exc_info=True
            )
            self._indice_cache = {}
            return self._indice_cache
        self._indice_cache = indice
        return indice


#: Alias de compatibilidade para o repositório do registro de fundos.
CvmFundRegistryRepository = CvmRegistroFundoRepository


__all__ = [
    "PARSER_VERSION",
    "REGISTRO_FUNDO_ARQUIVO",
    "REGISTRO_FUNDO_URL",
    "CvmFundRegistryRepository",
    "CvmRegistroFundoRepository",
    "parse_registro_classe",
    "parse_registro_fundo",
]
