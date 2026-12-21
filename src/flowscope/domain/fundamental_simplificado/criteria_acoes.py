"""Critérios atômicos de Graham e Buffett para ações no perfil simplificado."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.catalog import (
    CriterioSimplificadoDef,
    definicoes_buffett_acoes,
    definicoes_graham_acoes,
)
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.criteria_common import (
    criterio_binario_positivo,
    criterio_nao_aplicavel,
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
    calcular_graham_number,
    calcular_margem,
    mapear_curva,
)

_ZERO = Decimal(0)


def _por_id(
    definicoes: Sequence[CriterioSimplificadoDef],
) -> dict[str, CriterioSimplificadoDef]:
    """Indexa definições pelo identificador estável."""
    return {definicao.id: definicao for definicao in definicoes}


def _endividamento(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia endividamento preferindo dívida líquida/PL."""
    valor = dados.div_liquida_pl
    if valor is None:
        valor = dados.div_bruta_pl
    return criterio_por_curva(dados, definicao, valor)


def _pl(dados: DadosSimplificado, definicao: CriterioSimplificadoDef) -> ResultadoCriterio:
    """Avalia P/L, reprovando valor presente não positivo."""
    if dados.pl is not None and dados.pl <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.pl,
            justificativa="P/L não positivo: prejuízo ou múltiplo inválido.",
        )
    return criterio_por_curva(dados, definicao, dados.pl)


def _pvp(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia P/VP, reprovando patrimônio/VPA ou múltiplo não positivo."""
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
        justificativa_invalido="P/VP, VPA ou patrimônio não positivo.",
    )


def _margem_graham(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia margem de segurança Graham a partir de LPA, VPA e preço."""
    if dados.lpa is None or dados.vpa is None:
        return criterio_sem_dados(dados, definicao)
    if dados.lpa <= _ZERO or dados.vpa <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.lpa,
            justificativa="LPA ou VPA não positivo impede o Graham Number.",
        )
    numero = calcular_graham_number(dados.lpa, dados.vpa)
    margem = calcular_margem(numero, dados.preco)
    if margem is None:
        return criterio_sem_dados(
            dados, definicao, justificativa="Preço ausente para margem Graham."
        )
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.AVALIADO,
        escore=mapear_curva(margem, definicao.pontos),
        valor=margem,
        resultado_regra="curva versionada da margem Graham",
        formula=f"Graham Number={numero}; margem={margem}",
    )


def _mapear(valor: Decimal, definicao: CriterioSimplificadoDef) -> Decimal:
    """Mapeia valor pela curva da definição."""
    return mapear_curva(valor, definicao.pontos)


def _dy_coberto_acao(
    dados: DadosSimplificado, definicao: CriterioSimplificadoDef
) -> ResultadoCriterio:
    """Avalia DY somente com dividendos cobertos pelo lucro corrente."""
    if (
        dados.dy is None
        or dados.dy <= _ZERO
        or dados.dividendos_12m is None
        or dados.dividendos_12m <= _ZERO
        or dados.lucro_liquido is None
        or dados.lucro_liquido <= _ZERO
    ):
        return criterio_sem_dados(
            dados,
            definicao,
            justificativa="DY sem lucro positivo e dividendos cobertos.",
        )
    if dados.dividendos_12m > dados.lucro_liquido:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.dy,
            justificativa="Dividendos 12m superam o lucro corrente.",
        )
    return criterio_por_curva(dados, definicao, dados.dy)


def _condicao(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    valor: Decimal | None,
) -> ResultadoCriterio:
    """Avalia condição operacional corrente binária."""
    return criterio_binario_positivo(
        dados,
        definicao,
        valor,
        justificativa_ausente="Indicador corrente ausente.",
        justificativa_reprovado="Indicador corrente não positivo.",
    )


def _graham(dados: DadosSimplificado) -> tuple[ResultadoCriterio, ...]:
    """Monta os critérios de Graham para ação não financeira."""
    defs = _por_id(definicoes_graham_acoes())
    return (
        criterio_por_curva(dados, defs["gbs_g_liquidez_corrente"], dados.liquidez_corrente),
        _endividamento(dados, defs["gbs_g_endividamento"]),
        criterio_por_curva(dados, defs["gbs_g_roe"], dados.roe),
        criterio_por_curva(dados, defs["gbs_g_roic"], dados.roic),
        criterio_por_curva(
            dados, defs["gbs_g_margem_operacional"], dados.margem_operacional
        ),
        criterio_por_curva(dados, defs["gbs_g_margem_liquida"], dados.margem_liquida),
        criterio_por_curva(dados, defs["gbs_g_valor_mercado"], dados.valor_mercado),
        criterio_por_curva(dados, defs["gbs_g_volume_medio"], dados.volume_medio),
        _condicao(dados, defs["gbs_g_condicao_ebit"], dados.ebit),
        _condicao(dados, defs["gbs_g_condicao_lucro"], dados.lucro_liquido),
        _margem_graham(dados, defs["gbs_g_margem_graham"]),
        _pl(dados, defs["gbs_g_pl"]),
        _pvp(dados, defs["gbs_g_pvp"]),
        _dy_coberto_acao(dados, defs["gbs_g_dy_coberto"]),
    )


def _buffett(
    dados: DadosSimplificado, parametros: ParametrosSimplificados
) -> tuple[ResultadoCriterio, ...]:
    """Monta os critérios de Buffett para ação não financeira."""
    defs = _por_id(definicoes_buffett_acoes())
    valor_estimado = None
    if dados.lpa is not None and dados.lpa > _ZERO:
        valor_estimado = dados.lpa / parametros.taxa_exigida
    margem = calcular_margem(valor_estimado, dados.preco)
    criterio_valor = _criterio_valor_buffett(
        dados, defs["gbs_b_valor_estimado"], valor_estimado, margem
    )
    return (
        criterio_por_curva(dados, defs["gbs_b_roe"], dados.roe),
        criterio_por_curva(dados, defs["gbs_b_roic"], dados.roic),
        criterio_por_curva(
            dados, defs["gbs_b_margem_operacional"], dados.margem_operacional
        ),
        _endividamento(dados, defs["gbs_b_endividamento"]),
        _condicao(dados, defs["gbs_b_condicao_ebit"], dados.ebit),
        _condicao(dados, defs["gbs_b_condicao_lucro"], dados.lucro_liquido),
        _condicao(dados, defs["gbs_b_condicao_receita"], dados.receita),
        criterio_valor,
        _pl(dados, defs["gbs_b_pl"]),
        _pvp(dados, defs["gbs_b_pvp"]),
    )


def _criterio_valor_buffett(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    valor_estimado: Decimal | None,
    margem: Decimal | None,
) -> ResultadoCriterio:
    """Avalia o desconto sobre LPA / taxa exigida."""
    if dados.lpa is not None and dados.lpa <= _ZERO:
        return criterio_reprovado(
            dados,
            definicao,
            valor=dados.lpa,
            justificativa="LPA não positivo impede o proxy de desconto.",
        )
    if valor_estimado is None or dados.preco is None or margem is None:
        return criterio_sem_dados(
            dados,
            definicao,
            justificativa="LPA ou preço ausente para o proxy de valuation.",
        )
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.AVALIADO,
        escore=_mapear(margem, definicao),
        valor=margem,
        resultado_regra="curva versionada do desconto sobre LPA / 0,12",
        formula=f"valor_estimado={valor_estimado}; margem={margem}",
    )


def criterios_acoes(
    dados: DadosSimplificado,
    filosofia: Filosofia,
    parametros: ParametrosSimplificados,
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios completos de ação não financeira por filosofia."""
    if filosofia is Filosofia.GRAHAM:
        return _graham(dados)
    return _buffett(dados, parametros)


def criterios_bdr_inconclusiva(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios sem dados para BDR, sem usar indicadores locais."""
    definicoes = (
        definicoes_graham_acoes()
        if filosofia is Filosofia.GRAHAM
        else definicoes_buffett_acoes()
    )
    return tuple(
        criterio_sem_dados(
            dados,
            definicao,
            justificativa="Fundamentos da empresa subjacente ausentes.",
        )
        for definicao in definicoes
    )


def criterios_financeira_inconclusiva(
    dados: DadosSimplificado, filosofia: Filosofia
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios inconclusivos para banco/seguradora."""
    definicoes = (
        definicoes_graham_acoes()
        if filosofia is Filosofia.GRAHAM
        else definicoes_buffett_acoes()
    )
    ids_nao_aplicaveis = {
        "gbs_g_liquidez_corrente",
        "gbs_g_endividamento",
        "gbs_b_endividamento",
    }
    itens: list[ResultadoCriterio] = []
    for definicao in definicoes:
        if definicao.id in ids_nao_aplicaveis:
            itens.append(
                criterio_nao_aplicavel(
                    dados,
                    definicao,
                    "Indicador industrial não aplicável à instituição financeira.",
                )
            )
        else:
            itens.append(
                criterio_sem_dados(
                    dados,
                    definicao,
                    justificativa=(
                        "Indicador regulatório/setorial essencial ausente "
                        "no perfil simplificado."
                    ),
                )
            )
    return tuple(itens)


__all__ = [
    "criterios_acoes",
    "criterios_bdr_inconclusiva",
    "criterios_financeira_inconclusiva",
]
