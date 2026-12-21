"""Critérios atômicos do FII de tijolo no perfil simplificado."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.catalog import (
    CriterioSimplificadoDef,
    definicoes_fii_tijolo,
)
from flowscope.domain.fundamental_simplificado.criteria_common import (
    criterio_por_curva,
    criterio_reprovado,
    criterio_sem_dados,
    montar_criterio,
)
from flowscope.domain.fundamental_simplificado.models import (
    DadosSimplificado,
    EstadoCriterio,
    ResultadoCriterio,
)
from flowscope.domain.fundamental_simplificado.scoring import (
    calcular_margem,
    mapear_curva,
)

_ZERO = Decimal(0)


def _por_id(
    definicoes: Sequence[CriterioSimplificadoDef],
) -> dict[str, CriterioSimplificadoDef]:
    """Indexa definições pelo identificador estável."""
    return {definicao.id: definicao for definicao in definicoes}


def _cobertura_ffo(dados: DadosSimplificado) -> Decimal | None:
    """Retorna distribuições/FFO quando os insumos são positivos e presentes."""
    if (
        dados.ffo_12m is None
        or dados.dividendos_12m is None
        or dados.ffo_12m <= _ZERO
    ):
        return None
    return dados.dividendos_12m / dados.ffo_12m


def risco_grave_fii_tijolo(dados: DadosSimplificado) -> bool:
    """Indica risco grave confirmado em FII de tijolo."""
    patrimonial = next(
        (
            valor
            for valor in (dados.patrimonio, dados.vpa)
            if valor is not None
        ),
        None,
    )
    if patrimonial is not None and patrimonial <= _ZERO:
        return True
    if (
        dados.ffo_12m is not None
        and dados.ffo_12m <= _ZERO
        and dados.dividendos_12m is not None
        and dados.dividendos_12m > _ZERO
    ):
        return True
    cobertura = _cobertura_ffo(dados)
    return cobertura is not None and cobertura > Decimal(1)


def _criterio_vacancia(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia vacância reportada."""
    return criterio_por_curva(dados, definicao, dados.vacancia_media)


def _criterio_cobertura(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia cobertura das distribuições pelo FFO bruto."""
    if dados.ffo_12m is None or dados.dividendos_12m is None:
        return criterio_sem_dados(dados, definicao)
    if dados.dividendos_12m < _ZERO:
        return montar_criterio(
            dados,
            definicao,
            EstadoCriterio.CONFLITANTE,
            valor=dados.dividendos_12m,
            justificativa="Distribuições negativas inconsistentes com FFO.",
        )
    if dados.ffo_12m <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.ffo_12m,
            justificativa="FFO não positivo torna a cobertura inválida.",
        )
    cobertura = dados.dividendos_12m / dados.ffo_12m
    if cobertura > Decimal(1):
        return criterio_reprovado(
            dados,
            definicao,
            valor=cobertura,
            justificativa="Distribuições superam o FFO 12m.",
        )
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.AVALIADO,
        escore=mapear_curva(cobertura, definicao.pontos),
        valor=cobertura,
        resultado_regra=f"curva versionada → {mapear_curva(cobertura, definicao.pontos)}",
    )


def _criterio_qtd_imoveis(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia quantidade de imóveis como aproximação de escala."""
    if dados.qtd_imoveis is None:
        return criterio_sem_dados(dados, definicao)
    valor = Decimal(dados.qtd_imoveis)
    return criterio_por_curva(dados, definicao, valor)


def _criterio_nav(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia desconto sobre NAV ajustado parcial."""
    if dados.nav_ajustado is None:
        return criterio_sem_dados(
            dados,
            definicao,
            justificativa="NAV ajustado parcial ausente ou insuficiente.",
        )
    if dados.nav_ajustado <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.nav_ajustado,
            justificativa="NAV ajustado parcial não positivo.",
        )
    margem = calcular_margem(dados.nav_ajustado, dados.preco)
    if margem is None:
        return criterio_sem_dados(
            dados, definicao, justificativa="Preço ausente para desconto sobre NAV."
        )
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.AVALIADO,
        escore=mapear_curva(margem, definicao.pontos),
        valor=margem,
        resultado_regra="curva versionada do desconto sobre NAV parcial",
    )


def _criterio_pp_ffo(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia P/FFO, reprovando valor presente não positivo."""
    if dados.p_ffo is not None and dados.p_ffo <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.p_ffo,
            justificativa="P/FFO não positivo.",
        )
    return criterio_por_curva(dados, definicao, dados.p_ffo)


def _criterio_pvp(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia P/VP, reprovando valores presentes não positivos."""
    invalido = (
        (dados.pvp is not None and dados.pvp <= _ZERO)
        or (dados.vpa is not None and dados.vpa <= _ZERO)
        or (dados.patrimonio is not None and dados.patrimonio <= _ZERO)
    )
    return criterio_por_curva(
        dados,
        definicao,
        dados.pvp,
        invalido=invalido,
        justificativa_invalido="P/VP, VP ou patrimônio não positivo.",
    )


def _criterio_dy(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia DY somente com cobertura de FFO válida."""
    if dados.dy is None:
        return criterio_sem_dados(dados, definicao)
    if risco_grave_fii_tijolo(dados):
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.dy,
            justificativa="Distribuição sem cobertura por FFO.",
        )
    cobertura = _cobertura_ffo(dados)
    if cobertura is None:
        return criterio_sem_dados(
            dados, definicao, justificativa="Cobertura por FFO inválida ou ausente."
        )
    return criterio_por_curva(dados, definicao, dados.dy)


def criterios_fii_tijolo(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna o scorecard do FII de tijolo para a filosofia informada."""
    defs = _por_id(definicoes_fii_tijolo(filosofia))
    return (
        _criterio_vacancia(dados, defs["gbs_ft_vacancia"]),
        _criterio_cobertura(dados, defs["gbs_ft_cobertura_ffo"]),
        criterio_por_curva(dados, defs["gbs_ft_porte"], dados.valor_mercado),
        criterio_por_curva(dados, defs["gbs_ft_liquidez"], dados.volume_medio),
        criterio_por_curva(dados, defs["gbs_ft_cap_rate"], dados.cap_rate),
        criterio_por_curva(
            dados, defs["gbs_ft_geracao_operacional"], dados.ffo_receita_12m
        ),
        _criterio_qtd_imoveis(dados, defs["gbs_ft_qtd_imoveis"]),
        _criterio_nav(dados, defs["gbs_ft_nav_desconto"]),
        _criterio_pp_ffo(dados, defs["gbs_ft_p_ffo"]),
        _criterio_pvp(dados, defs["gbs_ft_pvp"]),
        _criterio_dy(dados, defs["gbs_ft_dy_coberto"]),
    )


__all__ = ["criterios_fii_tijolo", "risco_grave_fii_tijolo"]
