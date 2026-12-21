"""Porta de entrada de avaliações qualitativas assistidas por IA."""

import logging
from dataclasses import replace
from typing import Protocol, runtime_checkable

from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.qualitative import (
    AvaliacaoQualitativaIA,
    ResultadoValidacaoQualitativa,
    validar_avaliacao_qualitativa,
)

logger = logging.getLogger("flowscope")

_CAMPOS_QUALITATIVOS = {
    "moat": "moat",
    "gestao": "gestao",
    "gestao_fii": "gestao_fii",
    "compreensibilidade": "compreensibilidade",
    "previsibilidade": "previsibilidade",
    "governanca": "governanca",
    "governanca_fii": "governanca_fii",
}


@runtime_checkable
class QualitativeEvaluationProvider(Protocol):
    """Contrato de um provedor de avaliações qualitativas estruturadas."""

    def obter_avaliacao(
        self: "QualitativeEvaluationProvider", ticker: str, criterio: str
    ) -> AvaliacaoQualitativaIA | None:
        """Retorna a avaliação estruturada, ou ``None`` sem evidência."""
        ...


def validar_para_motor(
    avaliacao: AvaliacaoQualitativaIA,
    *,
    data_referencia: object = None,
    validade_dias: int = 365,
    contradicoes: tuple[str, ...] = (),
) -> ResultadoValidacaoQualitativa:
    """Valida a entrada qualitativa antes de usá-la no motor."""
    return validar_avaliacao_qualitativa(
        avaliacao,
        data_referencia=data_referencia,  # type: ignore[arg-type]
        validade_dias=validade_dias,
        contradicoes=contradicoes,
    )


def aplicar_qualitativas(
    dados: DadosAvaliacao,
    provider: QualitativeEvaluationProvider | None,
) -> DadosAvaliacao:
    """Incorpora rubricas qualitativas válidas aos campos do pacote."""
    if provider is None:
        return dados
    atual = dados
    for criterio, campo in _CAMPOS_QUALITATIVOS.items():
        try:
            avaliacao = provider.obter_avaliacao(dados.ticker, criterio)
        except Exception:
            logger.warning(
                "Falha ao ler avaliação qualitativa de %s/%s",
                dados.ticker,
                criterio,
                exc_info=True,
            )
            continue
        if avaliacao is None:
            continue
        validacao = validar_para_motor(
            avaliacao, data_referencia=dados.data_referencia
        )
        if not validacao.valida or validacao.valor_rubrica is None:
            continue
        atual = replace(atual, **{campo: validacao.valor_rubrica})
    return atual
