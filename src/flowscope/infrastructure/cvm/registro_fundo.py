"""Registro de fundos e classes da CVM (``registro_fundo_classe.zip``).

O arquivo é um snapshot corrente com CSVs ``registro_classe.csv`` e
``registro_fundo.csv``. As classes são indexadas pelo ``CNPJ_Classe``
normalizado e combinadas com o fundo correspondente; o download usa
``CvmDatasetDownloader`` com cache e revalidação condicional.
"""

import csv
import io
import logging
import unicodedata
from collections.abc import Mapping
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.datasets import (
    CvmDatasetDownloader,
    hash_sha256,
    parse_data,
)

logger = logging.getLogger("flowscope")

#: Diretório oficial do registro de fundos e classes da CVM.
REGISTRO_FUNDO_URL = "https://dados.cvm.gov.br/dados/FI/DOC/REGISTRO_FUNDO/DADOS"

#: Nome do arquivo ZIP do registro de fundos e classes.
REGISTRO_FUNDO_ARQUIVO = "registro_fundo_classe.zip"

#: Versão do parser/aquisição do registro de fundos.
PARSER_VERSION = "cvm-registro-fundo-v1"

_ALIASES_CNPJ_CLASSE = (
    "CNPJ_Classe",
    "CNPJ_Fundo_Classe",
    "CNPJ_FUNDO_CLASSE",
    "CNPJ",
)
_ALIASES_CNPJ_FUNDO = ("CNPJ_Fundo", "CNPJ_FUNDO")
_ALIASES_NOME_CLASSE = (
    "Nome_Classe",
    "Nome_Fundo_Classe",
    "Denominacao_Social_Classe",
    "Denom_Social_Classe",
)
_ALIASES_NOME_FUNDO = (
    "Nome_Fundo",
    "Denominacao_Social",
    "Denom_Social",
    "Nome_Empresarial",
)
_ALIASES_TIPO = ("Tipo_Classe", "Tipo_Fundo_Classe", "Tipo_Fundo", "Tipo")
_ALIASES_SITUACAO_CLASSE = (
    "Situacao_Classe",
    "Situacao_Fundo_Classe",
    "Situacao",
    "Situacao_Cadastral",
)
_ALIASES_SITUACAO_FUNDO = ("Situacao_Fundo", "Situacao_Cadastral_Fundo")
_ALIASES_PATRIMONIO = (
    "Patrimonio_Liquido",
    "Valor_Patrimonio_Liquido",
    "VL_PATRIM_LIQ",
    "PL",
)
_ALIASES_DATA_PATRIMONIO = (
    "Data_Patrimonio_Liquido",
    "Data_Patrimonio",
    "Data_Referencia_Patrimonio",
    "Data_Referencia",
    "Data_Competencia",
)
_ALIASES_ADMINISTRADOR = (
    "Nome_Administrador",
    "Administrador",
    "Administradora",
)
_ALIASES_CNPJ_ADMINISTRADOR = ("CNPJ_Administrador",)
_ALIASES_GESTOR = ("Nome_Gestor", "Gestor", "Gestora")
_ALIASES_CNPJ_GESTOR = ("CNPJ_Gestor",)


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


def _decimal(valor: object) -> Decimal | None:
    """Interpreta um decimal da CVM com ponto ou vírgula."""
    if valor is None:
        return None
    texto = str(valor).strip().replace(" ", "")
    if not texto:
        return None
    try:
        if "," in texto:
            return Decimal(texto.replace(".", "").replace(",", "."))
        return Decimal(texto)
    except (InvalidOperation, ValueError):
        return None


def _ler_linhas(conteudo: bytes) -> list[dict[str, object]]:
    """Lê um CSV da CVM (latin1, delimitador ``;``) como linhas normalizadas."""
    texto = conteudo.decode("latin1", errors="replace")
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
    if leitor.fieldnames is None:
        return []
    return [
        _linha_ci(linha)
        for linha in leitor
        if any(str(valor or "").strip() for valor in linha.values())
    ]


def _selecionar_csv(
    csvs: Mapping[str, bytes], marcador: str
) -> bytes | None:
    """Retorna o conteúdo do CSV cujo nome contém o marcador."""
    for nome, conteudo in csvs.items():
        if marcador in nome.lower():
            return conteudo
    return None


def _indexar_fundos(conteudo: bytes | None) -> dict[str, dict[str, object]]:
    """Indexa as linhas de ``registro_fundo.csv`` por CNPJ do fundo."""
    if conteudo is None:
        return {}
    fundos: dict[str, dict[str, object]] = {}
    for linha in _ler_linhas(conteudo):
        cnpj = normalizar_cnpj(_texto(linha, _ALIASES_CNPJ_FUNDO))
        if cnpj:
            fundos.setdefault(cnpj, linha)
    return fundos


def _dado_classe_fundo(
    classe: Mapping[str, object],
    fundo: Mapping[str, object],
    aliases_classe: tuple[str, ...],
    aliases_fundo: tuple[str, ...] | None = None,
) -> str | None:
    """Prefere o valor da classe e cai para o fundo quando ausente."""
    valor = _texto(classe, aliases_classe)
    if valor is not None:
        return valor
    if aliases_fundo is None:
        return None
    return _texto(fundo, aliases_fundo)


def _montar_classe(
    classe: Mapping[str, object],
    fundo: Mapping[str, object],
    cnpj_classe: str,
) -> RegistroClasseCvm:
    """Monta o registro de classe a partir das linhas de classe e fundo."""
    cnpj_fundo = _texto(classe, _ALIASES_CNPJ_FUNDO) or _texto(
        fundo, _ALIASES_CNPJ_FUNDO
    )
    return RegistroClasseCvm(
        cnpj_classe=cnpj_classe,
        cnpj_fundo=normalizar_cnpj(cnpj_fundo) or None,
        nome_classe=_texto(classe, _ALIASES_NOME_CLASSE) or None,
        nome_fundo=_texto(fundo, _ALIASES_NOME_FUNDO) or None,
        tipo_classe=_dado_classe_fundo(
            classe, fundo, _ALIASES_TIPO, _ALIASES_TIPO
        ),
        situacao_classe=_texto(classe, _ALIASES_SITUACAO_CLASSE) or None,
        situacao_fundo=_texto(fundo, _ALIASES_SITUACAO_FUNDO) or None,
        administrador=_dado_classe_fundo(
            classe, fundo, _ALIASES_ADMINISTRADOR, _ALIASES_ADMINISTRADOR
        ),
        cnpj_administrador=normalizar_cnpj(
            _dado_classe_fundo(
                classe,
                fundo,
                _ALIASES_CNPJ_ADMINISTRADOR,
                _ALIASES_CNPJ_ADMINISTRADOR,
            )
        )
        or None,
        gestor=_dado_classe_fundo(
            classe, fundo, _ALIASES_GESTOR, _ALIASES_GESTOR
        ),
        cnpj_gestor=normalizar_cnpj(
            _dado_classe_fundo(
                classe, fundo, _ALIASES_CNPJ_GESTOR, _ALIASES_CNPJ_GESTOR
            )
        )
        or None,
        patrimonio_liquido=_decimal(
            _dado_classe_fundo(
                classe, fundo, _ALIASES_PATRIMONIO, _ALIASES_PATRIMONIO
            )
        ),
        data_patrimonio=parse_data(
            _dado_classe_fundo(
                classe,
                fundo,
                _ALIASES_DATA_PATRIMONIO,
                _ALIASES_DATA_PATRIMONIO,
            )
        ),
    )


def parse_registro_fundo(
    csvs: Mapping[str, bytes],
) -> dict[str, RegistroClasseCvm]:
    """Indexa as classes do registro CVM por CNPJ de classe normalizado."""
    fundos = _indexar_fundos(_selecionar_csv(csvs, "registro_fundo"))
    conteudo_classes = _selecionar_csv(csvs, "registro_classe")
    if conteudo_classes is None:
        return {}
    indice: dict[str, RegistroClasseCvm] = {}
    for classe in _ler_linhas(conteudo_classes):
        cnpj_classe = normalizar_cnpj(_texto(classe, _ALIASES_CNPJ_CLASSE))
        if not cnpj_classe:
            continue
        cnpj_fundo = normalizar_cnpj(_texto(classe, _ALIASES_CNPJ_FUNDO))
        fundo = fundos.get(cnpj_fundo, {})
        registro = _montar_classe(classe, fundo, cnpj_classe)
        existente = indice.get(cnpj_classe)
        if existente is None or (registro.ativo and not existente.ativo):
            indice[cnpj_classe] = registro
    return indice


def parse_registro_classe(conteudo: bytes) -> dict[str, RegistroClasseCvm]:
    """Interpreta apenas o CSV de classes, sem o arquivo de fundos."""
    return parse_registro_fundo({"registro_classe.csv": conteudo})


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

    def get(
        self: "CvmRegistroFundoRepository",
        cnpj: str,
        reference_date: date | None = None,
    ) -> RegistroClasseCvm | None:
        """Retorna a classe do CNPJ normalizado, ou ``None`` quando ausente."""
        alvo = normalizar_cnpj(cnpj)
        if not alvo:
            return None
        return self._indice(reference_date).get(alvo)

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

    def _indice(
        self: "CvmRegistroFundoRepository",
        reference_date: date | None,
    ) -> dict[str, RegistroClasseCvm]:
        """Carrega, parseia e memoriza o índice do snapshot corrente."""
        ano = (reference_date or datetime.now(timezone.utc).date()).year
        try:
            data = self._downloader.baixar_ano(ano)
            digest = hash_sha256(data)
            if self._indice_cache is not None and self._digest_cache == digest:
                return self._indice_cache
            csvs = _extrair_csvs(self._downloader, data, ano)
            indice = parse_registro_fundo(csvs)
        except Exception:  # aquisição tolerante: ausência de dado
            logger.warning(
                "Falha ao carregar registro de fundos CVM", exc_info=True
            )
            return self._indice_cache or {}
        self._indice_cache = indice
        self._digest_cache = digest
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
