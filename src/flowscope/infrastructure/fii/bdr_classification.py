"""Validação de BDRs com dados da B3 e do cadastro CVM de estrangeiras."""

import logging
import unicodedata
from dataclasses import dataclass

from flowscope.domain.cvm import normalizar_cnpj
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.cvm.companhias_estrangeiras import (
    CvmCompanhiaEstrangeiraSource,
)

logger = logging.getLogger("flowscope")

#: Valores de ``typeBDR`` que confirmam um BDR registrado.
_TIPOS_BDR = frozenset({"DR1", "DR2", "DR3", "DRE", "BDR", "BDRS"})


@dataclass(frozen=True)
class ResultadoClassificacaoBdr:
    """Resultado tri-estado da validação de BDR.

    ``validado=True`` confirma BDR, ``False`` indica instrumento explicitamente
    não-BDR e ``None`` significa inconclusivo (fallback heurístico).
    """

    validado: bool | None
    fonte: str | None = None
    motivo: str | None = None

    @property
    def eh_bdr(self: "ResultadoClassificacaoBdr") -> bool | None:
        """Alias para ``validado``."""
        return self.validado

    @property
    def inconclusivo(self: "ResultadoClassificacaoBdr") -> bool:
        """Indica ausência de conclusão sobre o instrumento."""
        return self.validado is None

    @property
    def nao_bdr(self: "ResultadoClassificacaoBdr") -> bool:
        """Indica instrumento explicitamente identificado como não-BDR."""
        return self.validado is False

    @property
    def derivativo(self: "ResultadoClassificacaoBdr") -> bool:
        """Indica instrumento derivativo explicitamente não-BDR."""
        return self.validado is False and self.motivo == "derivativo"


def _normalizar(valor: object) -> str:
    """Normaliza texto para comparação sem acentos e em maiúsculas."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", str(valor or ""))
        if unicodedata.category(caractere) != "Mn"
    )
    return " ".join(sem_acento.upper().split())


class BdrClassifier:
    """Valida se um ticker candidato é BDR registrado na B3 ou na CVM."""

    def __init__(
        self: "BdrClassifier",
        fund_repository: B3FundRepository | None = None,
        cvm_source: CvmCompanhiaEstrangeiraSource | None = None,
        company_source: CvmCompanhiaEstrangeiraSource | None = None,
    ) -> None:
        """Inicializa o validador com as fontes B3 e CVM."""
        self._fund_repository = fund_repository or B3FundRepository()
        self._cvm_source = cvm_source or company_source

    def __call__(
        self: "BdrClassifier", ticker: str
    ) -> ResultadoClassificacaoBdr:
        """Permite usar o validador diretamente em ``classificar_ticker``."""
        return self.classificar(ticker)

    def validar(self: "BdrClassifier", ticker: str) -> bool | None:
        """Retorna ``True``/``False``/``None`` para BDR validado/não/inconclusivo."""
        return self.classificar(ticker).validado

    def classificar(
        self: "BdrClassifier", ticker: str
    ) -> ResultadoClassificacaoBdr:
        """Valida o ticker com B3 e CVM, tolerando falhas das fontes."""
        chave = ticker.strip().upper()
        try:
            dados = self._dados_b3(chave)
        except Exception:  # B3 indisponível: segue para CVM/heurístico
            logger.warning(
                "Falha ao validar BDR %s na B3", chave, exc_info=True
            )
            dados = None
        if dados is not None:
            explicito = self._resultado_b3(dados)
            if explicito is not None:
                return explicito
        try:
            cnpj = _cnpj_de(dados)
            if cnpj and self._cvm_source is not None:
                companhia = self._cvm_source.get(cnpj)
                if companhia is not None:
                    return ResultadoClassificacaoBdr(True, "cvm", "cadastro")
        except Exception:  # CVM indisponível: inconclusivo
            logger.warning(
                "Falha ao validar BDR %s na CVM", chave, exc_info=True
            )
        return ResultadoClassificacaoBdr(None, None, "inconclusivo")

    def _dados_b3(
        self: "BdrClassifier", ticker: str
    ) -> dict[str, object] | None:
        """Obtém a identidade de empresa listada na B3."""
        obter = getattr(self._fund_repository, "obter_empresa_listada", None)
        if not callable(obter):
            return None
        dados = obter(ticker)
        return dados if isinstance(dados, dict) else None

    def _resultado_b3(
        self: "BdrClassifier", dados: dict[str, object]
    ) -> ResultadoClassificacaoBdr | None:
        """Interpreta a identidade B3: derivativo, BDR ou inconclusivo."""
        if _eh_derivativo(dados):
            return ResultadoClassificacaoBdr(False, "b3", "derivativo")
        tipo_bdr = _type_bdr(dados)
        if tipo_bdr:
            if _tipo_bdr_valido(tipo_bdr):
                return ResultadoClassificacaoBdr(True, "b3", "typeBDR")
            if _tipo_bdr_nao_bdr(tipo_bdr):
                return ResultadoClassificacaoBdr(False, "b3", "typeBDR")
        return None


def _type_bdr(dados: dict[str, object]) -> str | None:
    """Extrai o ``typeBDR`` normalizado da identidade B3."""
    for chave in ("typeBDR", "typeBdr", "tipoBDR", "tipo_bdr", "bdrType"):
        valor = dados.get(chave)
        if valor is not None and str(valor).strip():
            return _normalizar(valor)
    return None


def _tipo_bdr_valido(tipo: str) -> bool:
    """Indica se o valor de ``typeBDR`` confirma um BDR registrado."""
    return tipo in _TIPOS_BDR or "BDR" in tipo


def _tipo_bdr_nao_bdr(tipo: str) -> bool:
    """Indica se o valor de ``typeBDR`` rejeita explicitamente o BDR."""
    return tipo in {"NAO", "NAO BDR", "N/A", "0", "NENHUM", "NENHUM BDR"}


def _eh_derivativo(dados: dict[str, object]) -> bool:
    """Detecta instrumento derivativo com segmento financeiro ou ISIN próprio."""
    isin = _normalizar(dados.get("isin") or dados.get("codigoISIN"))
    if isin.startswith("BRBMEF"):
        return True
    textos = " ".join(
        _normalizar(dados.get(chave))
        for chave in (
            "segmento",
            "segment",
            "setor",
            "sector",
            "tipo",
            "categoria",
            "segmentoAtuacao",
        )
    )
    if "DERIVATIV" in textos:
        return True
    return "FINANCEIRO" in textos and bool(isin)


def _cnpj_de(dados: dict[str, object] | None) -> str | None:
    """Extrai o CNPJ normalizado da identidade B3, ou ``None``."""
    if not dados:
        return None
    bruto = dados.get("cnpj") or dados.get("CNPJ")
    if not bruto:
        return None
    cnpj = normalizar_cnpj(str(bruto))
    return cnpj or None


#: Alias de compatibilidade para o validador de BDR.
ValidadorBdr = BdrClassifier


def resolver_classificacao_bdr(
    ticker: str,
    fund_repository: B3FundRepository | None = None,
    cvm_source: CvmCompanhiaEstrangeiraSource | None = None,
) -> ResultadoClassificacaoBdr:
    """Função de conveniência para validar um BDR."""
    return BdrClassifier(fund_repository, cvm_source).classificar(ticker)


__all__ = [
    "BdrClassifier",
    "ResultadoClassificacaoBdr",
    "ValidadorBdr",
    "resolver_classificacao_bdr",
]
