"""Serviço de aplicação para avaliar, persistir e auditar ratings."""

import itertools
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Protocol

from flowscope.application.fundamental.dados_analise import (
    dados_de_analise_fundamental,
)
from flowscope.application.fundamental.qualitative import (
    QualitativeEvaluationProvider,
    aplicar_qualitativas,
)
from flowscope.application.fundamental.series_historicas import (
    SeriesHistoricasProvider,
    aplicar_series_historicas,
)
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.fundamental import (
    GB_CRITERIA_V2,
    GB_PARAMS_V2,
    CatalogoGB,
    CausaMudanca,
    ParametrosGB,
    ResultadoAvaliacao,
    avaliar_dados,
    detectar_causas,
)
from flowscope.domain.fundamental.catalog import calibrar_parametros
from flowscope.domain.fundamental.dados import DadosAvaliacao

logger = logging.getLogger("flowscope")


class RatingStorePort(Protocol):
    """Contrato do store append-only de resultados."""

    def registrar(self: "RatingStorePort", resultado: ResultadoAvaliacao) -> None:
        """Acrescenta a execução ao histórico."""
        ...

    def historico(self: "RatingStorePort", ticker: str) -> list[ResultadoAvaliacao]:
        """Retorna o histórico do ticker."""
        ...

    def obter(
        self: "RatingStorePort", ticker: str, data_referencia: date | None = None
    ) -> ResultadoAvaliacao | None:
        """Retorna a execução mais recente aplicável."""
        ...


@dataclass(frozen=True)
class EvolucaoRating:
    """Mudança registrada entre duas execuções do mesmo ticker."""

    data: date | None
    recomendacao_anterior_graham: str | None
    recomendacao_nova_graham: str | None
    recomendacao_anterior_buffett: str | None
    recomendacao_nova_buffett: str | None
    causas: tuple[CausaMudanca, ...]


class AvaliacaoFundamentalService:
    """Orquestra avaliação, persistência, consulta e evolução."""

    def __init__(
        self: "AvaliacaoFundamentalService",
        store: RatingStorePort,
        *,
        parametros: ParametrosGB = GB_PARAMS_V2,
        catalogo: CatalogoGB = GB_CRITERIA_V2,
        series_provider: SeriesHistoricasProvider | None = None,
        qualitative_provider: QualitativeEvaluationProvider | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Inicializa o serviço com store e versões de parâmetros/critérios."""
        self._store = store
        self._parametros = parametros
        self._catalogo = catalogo
        self._series_provider = series_provider
        self._qualitative_provider = qualitative_provider
        self._now = now or (lambda: datetime.now(timezone.utc))

    @property
    def parametros(self: "AvaliacaoFundamentalService") -> ParametrosGB:
        """Retorna os parâmetros versionados correntes."""
        return self._parametros

    @property
    def catalogo(self: "AvaliacaoFundamentalService") -> CatalogoGB:
        """Retorna o catálogo versionado corrente."""
        return self._catalogo

    def usar_parametros(self: "AvaliacaoFundamentalService", parametros: ParametrosGB) -> None:
        """Troca os parâmetros apenas com versão válida."""
        from flowscope.domain.fundamental.catalog import validar_calibracao

        validar_calibracao(self._parametros, parametros)
        self._parametros = parametros

    def calibrar_parametros(
        self: "AvaliacaoFundamentalService", nova_versao: str, **mudancas: object
    ) -> ParametrosGB:
        """Calibra parâmetros em nova versão, preservando histórico antigo."""
        novos = calibrar_parametros(
            self._parametros, nova_versao, **mudancas
        )
        self._parametros = novos
        return novos

    def avaliar(
        self: "AvaliacaoFundamentalService",
        dados: DadosAvaliacao,
        *,
        registrar: bool = True,
        created_at: datetime | None = None,
    ) -> ResultadoAvaliacao:
        """Avalia um pacote normalizado e, por padrão, persiste o resultado."""
        com_series = aplicar_series_historicas(dados, self._series_provider)
        com_series = aplicar_qualitativas(com_series, self._qualitative_provider)
        resultado = avaliar_dados(
            com_series,
            parametros=self._parametros,
            catalogo=self._catalogo,
            created_at=created_at or self._now(),
        )
        if registrar:
            self._store.registrar(resultado)
        return resultado

    def avaliar_e_registrar(
        self: "AvaliacaoFundamentalService",
        dados: DadosAvaliacao,
        *,
        created_at: datetime | None = None,
    ) -> ResultadoAvaliacao:
        """Alias explícito para avaliação persistida."""
        return self.avaliar(dados, registrar=True, created_at=created_at)

    def avaliar_analise_fundamental(
        self: "AvaliacaoFundamentalService",
        analise: AnaliseFundamental,
        *,
        registrar: bool = True,
    ) -> ResultadoAvaliacao:
        """Avalia uma ``AnaliseFundamental`` já coletada."""
        return self.avaliar(
            dados_de_analise_fundamental(analise), registrar=registrar
        )

    def avaliar_lote(
        self: "AvaliacaoFundamentalService",
        analises: Iterable[AnaliseFundamental] | Mapping[str, AnaliseFundamental],
        *,
        registrar: bool = True,
    ) -> dict[str, ResultadoAvaliacao]:
        """Avalia várias análises isolando falhas por ticker."""
        itens = (
            analises.values()
            if isinstance(analises, Mapping)
            else list(analises)
        )
        resultados: dict[str, ResultadoAvaliacao] = {}
        for analise in itens:
            try:
                resultado = self.avaliar_analise_fundamental(
                    analise, registrar=registrar
                )
            except Exception:
                logger.warning(
                    "Falha ao avaliar %s", getattr(analise, "ticker", "?"),
                    exc_info=True,
                )
                continue
            resultados[resultado.ticker] = resultado
        return resultados

    def auditar(
        self: "AvaliacaoFundamentalService",
        ticker: str,
        data_referencia: date | None = None,
    ) -> ResultadoAvaliacao | None:
        """Recupera o resultado completo para auditoria."""
        return self._store.obter(ticker, data_referencia)

    def historico(self: "RatingStorePort", ticker: str) -> list[ResultadoAvaliacao]:
        """Retorna o histórico append-only do ticker."""
        return list(self._store.historico(ticker))

    def evolucao(
        self: "AvaliacaoFundamentalService", ticker: str
    ) -> list[EvolucaoRating]:
        """Deriva as mudanças entre execuções consecutivas do histórico."""
        historico = self.historico(ticker)
        evolucoes: list[EvolucaoRating] = []
        for anterior, atual in itertools.pairwise(historico):
            causas = detectar_causas(anterior, atual)
            if not causas:
                continue
            evolucoes.append(
                EvolucaoRating(
                    data=atual.data_referencia,
                    recomendacao_anterior_graham=_recomendacao(
                        anterior, "graham"
                    ),
                    recomendacao_nova_graham=_recomendacao(atual, "graham"),
                    recomendacao_anterior_buffett=_recomendacao(
                        anterior, "buffett"
                    ),
                    recomendacao_nova_buffett=_recomendacao(atual, "buffett"),
                    causas=causas,
                )
            )
        return evolucoes


def _recomendacao(resultado: ResultadoAvaliacao, filosofia: str) -> str | None:
    """Retorna a recomendação textual de uma filosofia do resultado."""
    alvo = (
        resultado.resultado_graham
        if filosofia == "graham"
        else resultado.resultado_buffett
    )
    return alvo.recomendacao.value if alvo is not None else None
