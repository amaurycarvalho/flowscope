"""Limitações explícitas dos derivados do pacote de avaliação."""

from flowscope.application.fundamental.dados_analise_derivados import (
    dy_cobertura,
    haircut_vacancia,
)
from flowscope.domain.fii import AnaliseFundamental


def _limitacoes_derivados(
    analise: AnaliseFundamental,
    tipo: str,
    subtipo: str,
) -> list[str]:
    itens: list[str] = []
    if tipo in ("ACAO", "BDR") and analise.lpa is not None and analise.lpa > 0:
        itens.append(
            "Valor intrínseco derivado por GB_VALUATION_V1: capitalização do "
            "LPA corrente a 12% ao ano, sem crescimento nem FCF."
        )
    if tipo in ("ACAO", "BDR") and (
        analise.roe is not None or analise.margem_operacional is not None
    ):
        itens.append(
            "Modo quantitativo inicial: ROE/margem correntes usados como proxy "
            "quando a série de 5 anos está ausente."
        )
    if dy_cobertura(analise) is not None:
        itens.append(
            "Cobertura do DY confirmada por payout corrente (DY x P/L), sem FCF."
        )
    if haircut_vacancia(analise, subtipo) is not None:
        itens.append(
            "NAV ajustado parcial: haircut de vacância igual à vacância média; "
            "laudo e concentração permanecem pendentes."
        )
    return itens


def limitacoes(
    analise: AnaliseFundamental,
    subtipo: str,
    tipo: str,
) -> tuple[str, ...]:
    """Registra as limitações dos derivados e proxies aplicados."""
    return (
        (
            "Avaliação montada a partir dos dados já coletados; lacunas "
            "históricas e de crédito permanecem SEM_DADOS."
        ),
        *_limitacoes_derivados(analise, tipo, subtipo),
    )
