"""Serviço de aplicação do perfil Graham/Buffett Simplificados."""

from __future__ import annotations

import itertools
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Protocol

from flowscope.application.fundamental_simplificado.adapter import (
    dados_simplificados_de_analise,
)
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.causa import (
    CausaMudancaSimplificada,
    detectar_causas_simplificadas,
)
from flowscope.domain.fundamental_simplificado.config import (
    GB_SIMPLE_V1,
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.engine import (
    avaliar_simplificado,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
    DadosSimplificado,
)

logger = logging.getLogger("flowscope")


class RatingSimplificadoStorePort(Protocol):
    """Contrato do store append-only de resultados simplificados."""

    def registrar(
        self: RatingSimplificadoStorePort, resultado: AvaliacaoSimplificada
    ) -> None:
        """Acrescenta a execução ao histórico."""
        ...

    def historico(
        self: RatingSimplificadoStorePort, ticker: str
    ) -> list[AvaliacaoSimplificada]:
        """Retorna o histórico do ticker."""
        ...

    def obter(
        self: RatingSimplificadoStorePort,
        ticker: str,
        data_referencia: date | None = None,
    ) -> AvaliacaoSimplificada | None:
        """Retorna a execução mais recente aplicável."""
        ...


@dataclass(frozen=True)
class EvolucaoSimplificada:
    """Mudança registrada entre duas execuções de um perfil."""

    data: date | None
    recomendacao_anterior_graham: str | None
    recomendacao_nova_graham: str | None
    recomendacao_anterior_buffett: str | None
    recomendacao_nova_buffett: str | None
    causas: tuple[CausaMudancaSimplificada, ...]


class AvaliacaoFundamentalSimplificadaService:
    """Orquestra avaliação, persistência, consulta e evolução simplificadas."""

    def __init__(
        self: AvaliacaoFundamentalSimplificadaService,
        store: RatingSimplificadoStorePort,
        *,
        parametros: ParametrosSimplificados = GB_SIMPLE_V1,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Inicializa o serviço com store e configuração versionada."""
        self._store = store
        self._parametros = parametros
        self._now = now or (lambda: datetime.now(timezone.utc))

    @property
    def parametros(self: AvaliacaoFundamentalSimplificadaService) -> ParametrosSimplificados:
        """Retorna os parâmetros versionados correntes."""
        return self._parametros

    def avaliar(
        self: AvaliacaoFundamentalSimplificadaService,
        dados: DadosSimplificado,
        *,
        registrar: bool = True,
        data_avaliacao: datetime | None = None,
    ) -> AvaliacaoSimplificada:
        """Avalia um pacote simplificado e, por padrão, persiste o resultado."""
        resultado = avaliar_simplificado(
            dados,
            parametros=self._parametros,
            data_avaliacao=data_avaliacao or self._now(),
        )
        if registrar:
            self._store.registrar(resultado)
        return resultado

    def avaliar_analise(
        self: AvaliacaoFundamentalSimplificadaService,
        analise: AnaliseFundamental,
        *,
        registrar: bool = True,
        data_avaliacao: datetime | None = None,
    ) -> AvaliacaoSimplificada:
        """Adapta e avalia uma ``AnaliseFundamental`` já coletada."""
        return self.avaliar(
            dados_simplificados_de_analise(analise),
            registrar=registrar,
            data_avaliacao=data_avaliacao,
        )

    avaliar_analise_fundamental = avaliar_analise

    def avaliar_lote(
        self: AvaliacaoFundamentalSimplificadaService,
        analises: Iterable[AnaliseFundamental] | Mapping[str, AnaliseFundamental],
        *,
        registrar: bool = True,
    ) -> dict[str, AvaliacaoSimplificada]:
        """Avalia várias análises isolando falhas por ticker."""
        itens = (
            analises.values()
            if isinstance(analises, Mapping)
            else list(analises)
        )
        resultados: dict[str, AvaliacaoSimplificada] = {}
        for analise in itens:
            try:
                resultado = self.avaliar_analise(
                    analise, registrar=registrar
                )
            except Exception:
                logger.warning(
                    "Falha ao avaliar %s no perfil simplificado",
                    getattr(analise, "ticker", "?"),
                    exc_info=True,
                )
                continue
            resultados[resultado.ticker] = resultado
        return resultados

    def auditar(
        self: AvaliacaoFundamentalSimplificadaService,
        ticker: str,
        data_referencia: date | None = None,
    ) -> AvaliacaoSimplificada | None:
        """Recupera o resultado simplificado para auditoria."""
        return self._store.obter(ticker, data_referencia)

    def historico(
        self: AvaliacaoFundamentalSimplificadaService, ticker: str
    ) -> list[AvaliacaoSimplificada]:
        """Retorna o histórico append-only do ticker no perfil."""
        return list(self._store.historico(ticker))

    def evolucao(
        self: AvaliacaoFundamentalSimplificadaService, ticker: str
    ) -> list[EvolucaoSimplificada]:
        """Deriva mudanças entre execuções consecutivas do histórico."""
        historico = self.historico(ticker)
        evolucoes: list[EvolucaoSimplificada] = []
        for anterior, atual in itertools.pairwise(historico):
            if anterior.perfil != atual.perfil:
                continue
            causas = detectar_causas_simplificadas(anterior, atual)
            if not causas:
                continue
            evolucoes.append(
                EvolucaoSimplificada(
                    data=atual.data_referencia,
                    recomendacao_anterior_graham=_recomendacao(
                        anterior, Filosofia.GRAHAM
                    ),
                    recomendacao_nova_graham=_recomendacao(
                        atual, Filosofia.GRAHAM
                    ),
                    recomendacao_anterior_buffett=_recomendacao(
                        anterior, Filosofia.BUFFETT
                    ),
                    recomendacao_nova_buffett=_recomendacao(
                        atual, Filosofia.BUFFETT
                    ),
                    causas=causas,
                )
            )
        return evolucoes


def _recomendacao(
    resultado: AvaliacaoSimplificada, filosofia: Filosofia
) -> str | None:
    """Retorna a recomendação textual de uma filosofia."""
    recomendacao = resultado.recomendacao(filosofia)
    return recomendacao.value if recomendacao is not None else None


__all__ = [
    "AvaliacaoFundamentalSimplificadaService",
    "EvolucaoSimplificada",
    "RatingSimplificadoStorePort",
]
