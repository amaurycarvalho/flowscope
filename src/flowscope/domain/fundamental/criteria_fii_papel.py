"""Critérios Graham e Buffett de FII de papel."""

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _criterio_cobertura,
    _criterio_endividamento_fii,
    _criterio_multiplos_fii,
    _criterio_nav,
    _criterio_rendimento_fii,
    _rubrica,
)
from flowscope.domain.fundamental.criteria_fii_credito import (
    _comb,
    _criterio_credito_papel,
    _criterio_inadimplencia,
    _criterio_ltv_concentracao,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import ResultadoCriterio


def criterios_fii_papel_graham(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios Graham de FII de papel."""
    return (
        _criterio_credito_papel("fp_credito", dados, catalogo),
        _criterio_ltv_concentracao("fp_ltv_concentracao", dados, catalogo),
        _criterio_inadimplencia(
            "fp_inadimplencia",
            dados,
            catalogo,
            motivo="Inadimplência e renegociação ausentes.",
        ),
        _criterio_cobertura(
            "fp_distribuicoes",
            dados,
            catalogo,
            motivo="Cobertura de distribuições ausente.",
        ),
        _criterio_endividamento_fii("fp_alavancagem", dados, catalogo),
        _rubrica(
            "fp_tamanho_liquidez",
            dados,
            dados.tamanho_liquidez,
            catalogo,
            motivo="Tamanho e liquidez ausentes.",
        ),
        _criterio_nav(
            "fp_nav_margem",
            dados,
            catalogo,
            motivo="Dados de crédito/NAV insuficientes para NAV ajustado.",
        ),
        _criterio_rendimento_fii("fp_rendimento", dados, catalogo),
        _criterio_multiplos_fii(
            "fp_multiplos",
            dados,
            catalogo,
            motivo="P/VP e P/FFO ausentes.",
        ),
    )

def criterios_fii_papel_buffett(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios Buffett de FII de papel."""
    return (
        _criterio_credito_papel("fb_credito", dados, catalogo),
        _rubrica("fb_gestao", dados, dados.gestao_fii, catalogo, motivo="Gestão ausente."),
        _comb(
            "fb_previsibilidade",
            dados,
            catalogo,
        ),
        _comb(
            "fb_indexadores",
            dados,
            catalogo,
        ),
        _criterio_endividamento_fii("fb_alavancagem", dados, catalogo),
        _rubrica(
            "fb_governanca",
            dados,
            dados.governanca_fii or dados.governanca,
            catalogo,
            motivo="Governança e transparência ausentes.",
        ),
        _criterio_nav(
            "fb_valor_intrinseco",
            dados,
            catalogo,
            motivo="Dados de crédito/NAV insuficientes para valor intrínseco.",
        ),
        _criterio_multiplos_fii(
            "fb_sanity",
            dados,
            catalogo,
            motivo="Rendimento e múltiplos ausentes.",
        ),
    )
