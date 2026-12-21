"""Critérios Graham e Buffett de FII de tijolo."""

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _combinar,
    _criterio_cobertura,
    _criterio_endividamento_fii,
    _criterio_multiplos_fii,
    _criterio_nav,
    _criterio_rendimento_fii,
    _rubrica,
)
from flowscope.domain.fundamental.criteria_fii_credito import _comb
from flowscope.domain.fundamental.criteria_fii_imoveis import (
    _criterio_concentracao,
    _criterio_contratos,
    _criterio_imoveis,
    _criterio_p_ffo,
    _criterio_sanity_pvp,
    _criterio_vacancia,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import ResultadoCriterio


def criterios_fii_tijolo_graham(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios Graham de FII de tijolo."""
    return (
        _criterio_imoveis("ft_imoveis", dados, catalogo),
        _criterio_vacancia("ft_vacancia", dados, catalogo),
        _criterio_concentracao(
            "ft_concentracao",
            dados,
            catalogo,
            motivo="Concentração imobiliária ausente.",
        ),
        _criterio_contratos("ft_contratos", dados, catalogo),
        _criterio_cobertura(
            "ft_cobertura_ffo",
            dados,
            catalogo,
            motivo="FFO/cobertura ausentes.",
        ),
        _criterio_endividamento_fii("ft_endividamento", dados, catalogo),
        _criterio_nav(
            "ft_nav_desconto",
            dados,
            catalogo,
            motivo="NAV ajustado ausente.",
        ),
        _criterio_p_ffo("ft_p_ffo", dados, catalogo),
        _criterio_rendimento_fii("ft_rendimento_cobertura", dados, catalogo),
        _criterio_sanity_pvp("ft_sanity_pvp", dados, catalogo),
    )

def criterios_fii_tijolo_buffett(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios Buffett de FII de tijolo."""
    return (
        _criterio_imoveis("fb_ativos_contratos", dados, catalogo),
        _rubrica(
            "fb_vantagem_localizacao",
            dados,
            dados.localizacao,
            catalogo,
            motivo="Localização e barreiras ausentes.",
        ),
        _rubrica(
            "fb_gestao_fii",
            dados,
            dados.gestao_fii,
            catalogo,
            motivo="Gestão e alocação ausentes.",
        ),
        _comb(
            "fb_previsibilidade_fii",
            dados,
            catalogo,
        ),
        _criterio_endividamento_fii("fb_endividamento_fii", dados, catalogo),
        _rubrica(
            "fb_rentabilidade_ffo",
            dados,
            dados.ffo_consistente,
            catalogo,
            motivo="FFO/rentabilidade consistente ausente.",
        ),
        _combinar(
            "fb_liquidez_governanca",
            dados,
            (dados.tamanho_liquidez, dados.governanca_fii or dados.governanca),
            catalogo,
            motivo="Liquidez e governança ausentes.",
            resultado_regra="Média de liquidez e governança.",
        ),
        _criterio_nav(
            "fb_valor_fii",
            dados,
            catalogo,
            motivo="NAV ajustado ausente.",
        ),
        _criterio_multiplos_fii(
            "fb_multiplos_fii",
            dados,
            catalogo,
            motivo="P/FFO e P/VP ausentes.",
        ),
    )
