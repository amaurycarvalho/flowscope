"""Critérios inconclusivos das demais classes no perfil simplificado."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fundamental.models_base import Dimensao, Filosofia
from flowscope.domain.fundamental_simplificado.catalog import (
    CriterioSimplificadoDef,
)
from flowscope.domain.fundamental_simplificado.criteria_common import (
    criterio_sem_dados,
)
from flowscope.domain.fundamental_simplificado.models import (
    DadosSimplificado,
    ResultadoCriterio,
)

_CEM = Decimal(100)


def _definicao(
    criterio_id: str,
    nome: str,
    filosofia: Filosofia,
    dimensao: Dimensao,
    justificativa: str,
) -> CriterioSimplificadoDef:
    """Monta definição auxiliar de critério essencial ausente."""
    return CriterioSimplificadoDef(
        id=criterio_id,
        nome=nome,
        filosofia=filosofia,
        dimensao=dimensao,
        peso=_CEM,
        formula="pendência essencial da classe",
        justificativa=justificativa,
    )


def _par_inconclusivo(
    dados: DadosSimplificado,
    filosofia: Filosofia,
    qualidade: tuple[str, str, str],
    preco: tuple[str, str, str],
) -> tuple[ResultadoCriterio, ...]:
    """Monta um critério sem dados em cada dimensão."""
    q_id, q_nome, q_just = qualidade
    p_id, p_nome, p_just = preco
    return (
        criterio_sem_dados(
            dados,
            _definicao(q_id, q_nome, filosofia, Dimensao.QUALIDADE, q_just),
            justificativa=q_just,
        ),
        criterio_sem_dados(
            dados,
            _definicao(p_id, p_nome, filosofia, Dimensao.PRECO, p_just),
            justificativa=p_just,
        ),
    )


def criterios_fii_papel(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de FII de papel sem dados de crédito."""
    return _par_inconclusivo(
        dados,
        filosofia,
        (
            "gbs_fii_papel_credito",
            "Crédito, garantias, LTV, inadimplência e concentração",
            "Dados de crédito essenciais ausentes; múltiplos não substituem.",
        ),
        (
            "gbs_fii_papel_preco",
            "NAV ajustado ao crédito e rendimento sustentável",
            "Preço e rendimento não substituem a análise de crédito.",
        ),
    )


def criterios_fii_hibrido(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de FII híbrido sem composição conhecida."""
    return _par_inconclusivo(
        dados,
        filosofia,
        (
            "gbs_fii_hibrido_composicao",
            "Composição ponderada da carteira",
            "Composição desconhecida impede avaliar como papel ou tijolo.",
        ),
        (
            "gbs_fii_hibrido_valuation",
            "Valuation da composição",
            "Sem composição não há valuation consistente.",
        ),
    )


def criterios_fiagro(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de FIAGRO sem composição predominante."""
    return _par_inconclusivo(
        dados,
        filosofia,
        (
            "gbs_fiagro_composicao",
            "Composição predominante e riscos dos ativos",
            "Composição e riscos dos ativos subjacentes ausentes.",
        ),
        (
            "gbs_fiagro_valuation",
            "Valuation dependente da composição",
            "Critérios dependem da composição predominante desconhecida.",
        ),
    )


def criterios_fiinfra(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de FIINFRA sem dados específicos."""
    return _par_inconclusivo(
        dados,
        filosofia,
        (
            "gbs_fiinfra_ativos",
            "Concessões, contratos, regulação e geração de caixa",
            "Dados específicos de infraestrutura ausentes.",
        ),
        (
            "gbs_fiinfra_valuation",
            "Valuation de concessões e contratos",
            "Sem dados específicos não se reutiliza FII imobiliário.",
        ),
    )


def criterios_etf(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de ETF sem look-through."""
    return _par_inconclusivo(
        dados,
        filosofia,
        (
            "gbs_etf_look_through",
            "Look-through dos ativos subjacentes",
            "Sem composição/look-through não há fundamentos agregados.",
        ),
        (
            "gbs_etf_valuation",
            "Valuation agregado da carteira",
            "Custos, liquidez e tracking não são avaliação Graham/Buffett.",
        ),
    )


def criterios_classe_inconclusiva(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Despacha critérios sem score das classes com risco essencial ausente."""
    classe = dados.classe_normalizada
    subtipo = dados.sub_tipo
    if classe == "FII":
        return _criterios_fii_por_subtipo(dados, filosofia, subtipo)
    if classe == "ETF":
        return criterios_etf(dados, filosofia)
    return ()


def _criterios_fii_por_subtipo(
    dados: DadosSimplificado, filosofia: Filosofia, subtipo: str
) -> tuple[ResultadoCriterio, ...]:
    """Seleciona critérios de FII conforme subtipo inconclusivo."""
    if subtipo == "papel":
        return criterios_fii_papel(dados, filosofia)
    if subtipo == "hibrido":
        return criterios_fii_hibrido(dados, filosofia)
    if subtipo == "fiagro":
        return criterios_fiagro(dados, filosofia)
    if subtipo == "fiinfra":
        return criterios_fiinfra(dados, filosofia)
    return criterios_fii_hibrido(dados, filosofia)


__all__ = [
    "criterios_classe_inconclusiva",
    "criterios_etf",
    "criterios_fiagro",
    "criterios_fii_hibrido",
    "criterios_fii_papel",
    "criterios_fiinfra",
]
