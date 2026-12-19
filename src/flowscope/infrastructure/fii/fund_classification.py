"""Classificação de fundos pela identidade B3 e registro da CVM."""

import logging
from collections.abc import Callable

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.domain.fii import (
    FonteClassificacao,
    SubTipoAcao,
    TipoAtivo,
)
from flowscope.domain.fii.classification import ClassificacaoAtivo
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.cvm.registro_fundo import (
    CvmRegistroFundoRepository,
)

logger = logging.getLogger("flowscope")

#: Mapeamento do ``Tipo_Classe`` da CVM para o tipo de ativo do domínio.
TIPOS_CLASSE_CVM: dict[str, TipoAtivo] = {
    "FIIM": TipoAtivo.ETF,
    "FII": TipoAtivo.FII,
}

#: Categorias da B3 que identificam ETFs.
_CATEGORIAS_ETF_B3 = frozenset(
    {
        "ETF",
        "ETF-RF",
        "ETF-FII",
        "ETF-CRIPTO",
        "ETF-INT-RF",
        "ETF-MOEDA",
    }
)


class CvmFundClassificationResolver:
    """Resolve a classificação de um fundo por B3 (CNPJ) e registro CVM."""

    def __init__(
        self: "CvmFundClassificationResolver",
        registry: CvmRegistroFundoRepository | None = None,
        fund_repository: B3FundRepository | None = None,
        cnpj_resolver: Callable[[str], str | None] | None = None,
        tipo_b3_resolver: Callable[[str], str | None] | None = None,
    ) -> None:
        """Inicializa o resolvedor com o registro CVM e a identidade B3."""
        self._registry = registry or CvmRegistroFundoRepository()
        self._fund_repository = fund_repository or B3FundRepository()
        self._cnpj_resolver = cnpj_resolver
        self._tipo_b3_resolver = tipo_b3_resolver

    def __call__(
        self: "CvmFundClassificationResolver", ticker: str
    ) -> ClassificacaoAtivo | None:
        """Permite usar o resolvedor diretamente em ``classificar_ticker``."""
        return self.classificar(ticker)

    def classificar(
        self: "CvmFundClassificationResolver", ticker: str
    ) -> ClassificacaoAtivo | None:
        """Classifica o ticker pelo registro CVM, caindo para a categoria B3."""
        chave = ticker.strip().upper()
        try:
            cnpj, tipo_b3 = self._identidade(chave)
            registro = self._registro_cvm(cnpj)
            if registro is not None:
                return _classificacao_do_registro(chave, registro)
            return _classificacao_da_categoria_b3(chave, tipo_b3)
        except Exception:  # classificação tolerante por ticker
            logger.warning(
                "Falha ao classificar fundo CVM de %s", chave, exc_info=True
            )
            return None

    def _identidade(
        self: "CvmFundClassificationResolver", ticker: str
    ) -> tuple[str | None, str | None]:
        """Obtém ``(CNPJ, tipo_fund)`` da identidade B3 do ticker."""
        if self._cnpj_resolver is not None:
            cnpj = self._cnpj_resolver(ticker)
        else:
            cnpj = self._cnpj_da_b3(ticker)
        tipo_b3 = None
        if self._tipo_b3_resolver is not None:
            tipo_b3 = self._tipo_b3_resolver(ticker)
        elif self._fund_repository is not None:
            tipo_b3 = self._tipo_b3(ticker)
        return normalizar_cnpj(cnpj) or None, tipo_b3

    def _cnpj_da_b3(
        self: "CvmFundClassificationResolver", ticker: str
    ) -> str | None:
        """Resolve o CNPJ da classe pela identidade persistida/consultada na B3."""
        if self._fund_repository is None:
            return None
        fundo = self._fund_repository.find_by_ticker(ticker)
        if fundo is None:
            return None
        return normalizar_cnpj(fundo.trading_name) or None

    def _tipo_b3(
        self: "CvmFundClassificationResolver", ticker: str
    ) -> str | None:
        """Resolve o ``type_fund`` da B3, tolerando repositórios mínimos."""
        obter = getattr(self._fund_repository, "obter_tipo_fundo", None)
        if callable(obter):
            return obter(ticker)
        tipo = getattr(self._fund_repository, "tipo_fundo", None)
        if callable(tipo):
            try:
                return tipo(ticker)
            except Exception:  # identidade opcional
                return None
        return None

    def _registro_cvm(
        self: "CvmFundClassificationResolver", cnpj: str | None
    ) -> RegistroClasseCvm | None:
        """Consulta a classe no registro CVM pelo CNPJ normalizado."""
        if not cnpj or self._registry is None:
            return None
        obter = getattr(self._registry, "get", None)
        if not callable(obter):
            return None
        return obter(cnpj)


def _classificacao_do_registro(
    ticker: str, registro: RegistroClasseCvm
) -> ClassificacaoAtivo | None:
    """Retorna a classificação determinística de uma classe CVM ativa."""
    if not registro.ativo:
        return None
    tipo = _tipo_de_classe(registro.tipo_classe)
    if tipo is None:
        return None
    return _classificacao(ticker, tipo, FonteClassificacao.CVM)


def _tipo_de_classe(tipo_classe: str | None) -> TipoAtivo | None:
    """Mapeia o texto descritivo de ``Tipo_Classe`` para o tipo de ativo."""
    texto = (tipo_classe or "").strip().upper()
    if "FIIM" in texto:
        return TipoAtivo.ETF
    if "FII" in texto:
        return TipoAtivo.FII
    return TIPOS_CLASSE_CVM.get(texto)


def _classificacao_da_categoria_b3(
    ticker: str, tipo_b3: str | None
) -> ClassificacaoAtivo | None:
    """Usa a categoria B3 como fallback quando o registro CVM está ausente."""
    categoria = (tipo_b3 or "").strip().upper()
    if categoria not in _CATEGORIAS_ETF_B3:
        return None
    return _classificacao(ticker, TipoAtivo.ETF, FonteClassificacao.B3)


def _classificacao(
    ticker: str, tipo: TipoAtivo, fonte: FonteClassificacao
) -> ClassificacaoAtivo:
    """Monta a classificação determinística com o sub-tipo adequado."""
    sub_tipo = SubTipoAcao.ETF if tipo is TipoAtivo.ETF else None
    return ClassificacaoAtivo(
        ticker=ticker,
        tipo=tipo,
        sub_tipo=sub_tipo,
        fonte=fonte,
    )


__all__ = [
    "TIPOS_CLASSE_CVM",
    "CvmFundClassificationResolver",
]
