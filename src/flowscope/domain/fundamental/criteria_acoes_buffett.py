"""Critérios Buffett determinísticos para ações e BDRs."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_acoes_comuns import (
    _PONTOS_DIVIDA_LIQUIDA,
    _PONTOS_IDENTIDADE,
    _PONTOS_MARGEM,
    _criterio_rubrica,
    _estado_sem_fundamentos,
    _overlay_bdr,
    _razao,
    _sem_fundamentos_bdr,
    _subescore,
)
from flowscope.domain.fundamental.criteria_common import (
    criterio_mapeado,
    montar_resultado,
    nao_aplicavel,
    sem_dados,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    ClasseEconomica,
    EstadoCriterio,
    Filosofia,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import (
    calcular_margem_seguranca,
    media_disponiveis,
)

_CEM = Decimal(100)
_ZERO = Decimal(0)


def _criterio_roe(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia consistência do ROE em cinco anos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_roe", dados, catalogo)
    return criterio_mapeado(
        "b_roe",
        dados,
        dados.roe_5a(),
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(0)),
            (Decimal("0.08"), Decimal(40)),
            (Decimal("0.12"), Decimal(75)),
            (Decimal("0.15"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="ROE médio de 5 anos.",
        unidade="fração",
        justificativa_sem_dados="Série histórica de ROE ausente.",
        catalogo=catalogo,
    )

def _criterio_roic(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia ROIC frente ao custo de capital ou limiar explícito."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_roic", dados, catalogo)
    if dados.roic is None:
        return sem_dados(
            "b_roic",
            dados,
            motivo="ROIC ausente.",
            catalogo=catalogo,
        )
    if dados.wacc is not None and dados.roic <= dados.wacc:
        return criterio_mapeado(
            "b_roic",
            dados,
            dados.roic - dados.wacc,
            (
                (Decimal(-1), Decimal(0)),
                (Decimal(0), Decimal(0)),
                (Decimal("0.02"), Decimal(60)),
                (Decimal("0.04"), Decimal(100)),
                (Decimal(10), Decimal(100)),
            ),
            formula="ROIC - WACC",
            unidade="fração",
            resultado_extra="Spread ROIC-WACC não positivo.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "b_roic",
        dados,
        dados.roic,
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(0)),
            (Decimal("0.08"), Decimal(40)),
            (Decimal("0.12"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="ROIC >= limiar explícito (proxy de WACC).",
        unidade="fração",
        resultado_extra="Limitação: WACC ausente; limiar explícito de 12%.",
        catalogo=catalogo,
    )

def _criterio_margens(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia margem operacional média e dispersão em cinco anos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_margens", dados, catalogo)
    media = dados.margem_operacional_5a()
    if media is None:
        return sem_dados(
            "b_margens",
            dados,
            motivo="Série histórica de margem operacional ausente.",
            catalogo=catalogo,
        )
    base = _subescore(
        media,
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(0)),
            (Decimal("0.05"), Decimal(40)),
            (Decimal("0.10"), Decimal(70)),
            (Decimal("0.15"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
    )
    escore = base
    if dados.margem_operacional_dispersao is not None:
        penalidade = max(dados.margem_operacional_dispersao, Decimal(0)) * _CEM
        escore = max(_ZERO, (base or _ZERO) - penalidade)
    return montar_resultado(
        "b_margens",
        estado=EstadoCriterio.AVALIADO,
        escore=escore,
        dados=dados,
        valor_observado={
            "media": media,
            "dispersao": dados.margem_operacional_dispersao,
        },
        formula="Margem operacional média com penalidade de dispersão.",
        catalogo=catalogo,
    )

def _criterio_endividamento(
    dados: DadosAvaliacao, catalogo: CatalogoGB, economia: ClasseEconomica
) -> ResultadoCriterio:
    """Avalia endividamento sustentável, tratando financeiras."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_endividamento", dados, catalogo)
    if economia in (ClasseEconomica.BANCO, ClasseEconomica.SEGURADORA):
        return nao_aplicavel(
            "b_endividamento",
            dados,
            justificativa=(
                "Endividamento industrial não se aplica a instituição financeira "
                "ou seguradora."
            ),
            catalogo=catalogo,
        )
    valor = (
        dados.div_liquida_pl
        if dados.div_liquida_pl is not None
        else dados.div_bruta_pl
    )
    if (
        valor is not None
        and dados.div_liquida_ebitda is not None
        and dados.div_liquida_ebitda > Decimal("4.0")
    ):
        valor = max(valor, Decimal("1.5"))
    return criterio_mapeado(
        "b_endividamento",
        dados,
        valor,
        _PONTOS_DIVIDA_LIQUIDA,
        formula="Dívida líquida/PL com sanity de dívida líquida/EBITDA.",
        unidade="x",
        justificativa_sem_dados="Dívida líquida/PL ausente.",
        catalogo=catalogo,
    )

def _criterio_conversao_caixa(
    dados: DadosAvaliacao, catalogo: CatalogoGB, economia: ClasseEconomica
) -> ResultadoCriterio:
    """Avalia conversão de lucro em caixa."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_conversao_caixa", dados, catalogo)
    if economia in (ClasseEconomica.BANCO, ClasseEconomica.SEGURADORA):
        return nao_aplicavel(
            "b_conversao_caixa",
            dados,
            justificativa="Fluxo de caixa livre tradicional não se aplica a financeira/seguradora.",
            catalogo=catalogo,
        )
    ratio = dados.fcf_lucro_ratio or _razao(dados.fcf, dados.lucro_liquido)
    return criterio_mapeado(
        "b_conversao_caixa",
        dados,
        ratio,
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(0)),
            (Decimal("0.5"), Decimal(50)),
            (Decimal("0.8"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="FCF / lucro líquido",
        unidade="fração",
        justificativa_sem_dados="Fluxo de caixa livre/lucro ausente.",
        catalogo=catalogo,
    )

def _criterio_crescimento_buffett(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia crescimento econômico sustentável."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_crescimento", dados, catalogo)
    return criterio_mapeado(
        "b_crescimento",
        dados,
        dados.cagr_receita(),
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(30)),
            (Decimal("0.05"), Decimal(70)),
            (Decimal("0.08"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="CAGR de receita/LPA.",
        unidade="fração ao ano",
        justificativa_sem_dados="Série histórica de receita/LPA ausente.",
        catalogo=catalogo,
    )

def _criterio_previsibilidade(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia previsibilidade por rubrica ou anos positivos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_previsibilidade", dados, catalogo)
    if dados.previsibilidade is not None:
        return _criterio_rubrica(
            "b_previsibilidade",
            dados,
            dados.previsibilidade,
            catalogo,
        )
    anos = dados.previsibilidade_anos_positivos
    if anos is None and dados.serie_lucros_10a:
        serie = dados.serie_lucros_10a
        anos = sum(1 for v in serie if v is not None and v > 0)
    if anos is None:
        return sem_dados(
            "b_previsibilidade",
            dados,
            motivo="Série histórica de lucros ausente.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "b_previsibilidade",
        dados,
        Decimal(anos),
        (
            (Decimal(0), Decimal(0)),
            (Decimal(5), Decimal(50)),
            (Decimal(8), Decimal(80)),
            (Decimal(10), Decimal(100)),
        ),
        formula="Anos positivos na série histórica.",
        unidade="anos",
        catalogo=catalogo,
    )

def _criterio_valor_intrinseco(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia margem de segurança sobre o valor intrínseco."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_valor_intrinseco", dados, catalogo)
    margem = calcular_margem_seguranca(dados.valor_intrinseco, dados.preco)
    if margem is None:
        return sem_dados(
            "b_valor_intrinseco",
            dados,
            motivo="Valor intrínseco ou preço ausente/inconsistente.",
            formula="(valor intrínseco - preço) / valor intrínseco",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "b_valor_intrinseco",
        dados,
        margem,
        _PONTOS_MARGEM,
        formula="(valor intrínseco - preço) / valor intrínseco",
        unidade="fração",
        valor_observado={
            "valor_intrinseco": dados.valor_intrinseco,
            "preco": dados.preco,
        },
        catalogo=catalogo,
    )

def _criterio_multiplos(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia múltiplos apenas como sanity check."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("b_multiplos_sanidade", dados, catalogo)
    if dados.multiplos_sanidade is not None:
        return criterio_mapeado(
            "b_multiplos_sanidade",
            dados,
            dados.multiplos_sanidade,
            _PONTOS_IDENTIDADE,
            formula="Sanity check de múltiplos.",
            unidade="pontos",
            catalogo=catalogo,
        )
    pl_score = _subescore(
        dados.pl,
        (
            (Decimal(0), Decimal(100)),
            (Decimal(15), Decimal(100)),
            (Decimal(20), Decimal(50)),
            (Decimal(30), Decimal(0)),
            (Decimal(1000), Decimal(0)),
        ),
    )
    pvp_score = _subescore(
        dados.pvp,
        (
            (Decimal(0), Decimal(100)),
            (Decimal(1), Decimal(100)),
            (Decimal("1.5"), Decimal(75)),
            (Decimal(3), Decimal(0)),
            (Decimal(1000), Decimal(0)),
        ),
    )
    escore = media_disponiveis((pl_score, pvp_score))
    if escore is None:
        return sem_dados(
            "b_multiplos_sanidade",
            dados,
            motivo="Múltiplos de sanidade ausentes.",
            catalogo=catalogo,
        )
    return montar_resultado(
        "b_multiplos_sanidade",
        estado=EstadoCriterio.AVALIADO,
        escore=escore,
        dados=dados,
        valor_observado={"pl": dados.pl, "pvp": dados.pvp},
        resultado_regra="Sanity check de P/L e P/VP; não é valuation isolado.",
        catalogo=catalogo,
    )

def criterios_buffett_acoes(
    dados: DadosAvaliacao,
    catalogo: CatalogoGB = GB_CRITERIA_V1,
) -> tuple[ResultadoCriterio, ...]:
    """Retorna todos os critérios Buffett de ações e BDRs."""
    economia = dados.economia()
    sem_subjacente = _sem_fundamentos_bdr(dados)
    return (
        _criterio_rubrica(
            "b_moat",
            dados,
            dados.moat,
            catalogo,
            sem_fundamentos=sem_subjacente,
            motivo="Moat sem evidência qualitativa/fonte rastreável.",
        ),
        _criterio_rubrica(
            "b_gestao",
            dados,
            dados.gestao,
            catalogo,
            sem_fundamentos=sem_subjacente,
        ),
        _criterio_rubrica(
            "b_compreensibilidade",
            dados,
            dados.compreensibilidade,
            catalogo,
            sem_fundamentos=sem_subjacente,
        ),
        _criterio_roe(dados, catalogo),
        _criterio_roic(dados, catalogo),
        _criterio_margens(dados, catalogo),
        _criterio_endividamento(dados, catalogo, economia),
        _criterio_conversao_caixa(dados, catalogo, economia),
        _criterio_crescimento_buffett(dados, catalogo),
        _criterio_previsibilidade(dados, catalogo),
        _criterio_valor_intrinseco(dados, catalogo),
        _criterio_multiplos(dados, catalogo),
        *_overlay_bdr(dados, Filosofia.BUFFETT, catalogo),
    )
