"""Critérios Graham e Buffett de FIINFRAs."""

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _combinar,
    _criterio_endividamento_fii,
    _criterio_multiplos_fii,
    _criterio_nav,
    _criterio_rendimento_fii,
    _rubrica,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import ResultadoCriterio


def _criterios_fiinfra(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> tuple[ResultadoCriterio, ...]:
    """Critérios Graham de FIINFRA sem reutilizar FII imobiliário."""
    return (
        _combinar(
            "fg_credito",
            dados,
            (dados.natureza_ativos, dados.concessoes_contratos),
            catalogo,
            motivo="Natureza dos ativos e concessões/contratos ausentes.",
            resultado_regra="Ativos, contratos e concessões de infraestrutura.",
        ),
        _rubrica(
            "fg_producao",
            dados,
            dados.regulacao,
            catalogo,
            motivo="Regulação ausente.",
        ),
        _rubrica(
            "fg_distribuicoes",
            dados,
            dados.geracao_caixa_fiinfra,
            catalogo,
            motivo="Geração de caixa de infraestrutura ausente.",
        ),
        _rubrica(
            "fg_concentracao",
            dados,
            dados.governanca_fii or dados.governanca,
            catalogo,
            motivo="Governança ausente.",
        ),
        _criterio_nav(
            "fg_valuation",
            dados,
            catalogo,
            motivo="Valuation/NAV ajustado ausente.",
        ),
        _criterio_rendimento_fii("fg_rendimento", dados, catalogo),
        _criterio_multiplos_fii(
            "fg_sanity",
            dados,
            catalogo,
            motivo="Múltiplos ausentes.",
        ),
    )

def _criterios_fiinfra_buffett(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> tuple[ResultadoCriterio, ...]:
    """Critérios Buffett de FIINFRA específicos de infraestrutura."""
    return (
        _rubrica(
            "fb_fg_qualidade",
            dados,
            dados.natureza_ativos,
            catalogo,
            motivo="Natureza dos ativos ausente.",
        ),
        _rubrica(
            "fb_fg_gestao",
            dados,
            dados.governanca_fii or dados.governanca,
            catalogo,
            motivo="Governança ausente.",
        ),
        _rubrica(
            "fb_fg_previsibilidade",
            dados,
            dados.geracao_caixa_fiinfra,
            catalogo,
            motivo="Geração de caixa/previsibilidade ausente.",
        ),
        _rubrica(
            "fb_fg_riscos",
            dados,
            dados.regulacao,
            catalogo,
            motivo="Regulação/riscos ausentes.",
        ),
        _criterio_endividamento_fii("fb_fg_alavancagem", dados, catalogo),
        _criterio_nav(
            "fb_fg_valor",
            dados,
            catalogo,
            motivo="Valor intrínseco/NAV ajustado ausente.",
        ),
        _criterio_multiplos_fii(
            "fb_fg_sanity",
            dados,
            catalogo,
            motivo="Múltiplos ausentes.",
        ),
    )
