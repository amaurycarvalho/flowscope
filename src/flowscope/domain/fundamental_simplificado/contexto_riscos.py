"""Riscos graves confirmáveis do perfil simplificado."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fundamental.models_base import Bloqueio, EvidenciaAvaliacao
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.criteria_fii import (
    risco_grave_fii_tijolo,
)
from flowscope.domain.fundamental_simplificado.models_dados import (
    DadosSimplificado,
)

_ZERO = Decimal(0)


def _evidencia_risco(
    dados: DadosSimplificado, formula: str, valor: object, resultado: str
) -> EvidenciaAvaliacao:
    """Monta evidência de bloqueio/risco."""
    return EvidenciaAvaliacao(
        criterio="risco_grave",
        formula=formula,
        valor_observado=valor,
        data_referencia=dados.data_referencia,
        fontes=dados.fontes,
        resultado_regra=resultado,
    )


def _riscos_acao(
    dados: DadosSimplificado, parametros: ParametrosSimplificados
) -> tuple[Bloqueio, ...]:
    """Monta riscos graves de ação não financeira."""
    patrimonial = dados.patrimonio if dados.patrimonio is not None else dados.vpa
    confirmado_patrimonio = patrimonial is not None and patrimonial <= _ZERO
    pl_confirmado = (
        dados.div_liquida_pl is not None
        and dados.div_liquida_pl > parametros.div_liquida_pl_maxima
    )
    ebitda_confirmado = (
        dados.div_liquida_ebitda is not None
        and dados.div_liquida_ebitda > parametros.div_liquida_ebitda_maxima
    )
    return (
        Bloqueio(
            id="gbs_risco_patrimonio",
            descricao="Patrimônio líquido não positivo",
            confirmado=confirmado_patrimonio,
            evidencia=_evidencia_risco(
                dados,
                "patrimônio líquido <= 0",
                patrimonial,
                "CONFIRMADO" if confirmado_patrimonio else "NAO_CONFIRMADO",
            ),
        ),
        Bloqueio(
            id="gbs_risco_endividamento_pl",
            descricao="Dívida líquida/PL acima de 1,5",
            confirmado=pl_confirmado,
            evidencia=_evidencia_risco(
                dados,
                "dívida líquida/PL > 1,5",
                dados.div_liquida_pl,
                "CONFIRMADO" if pl_confirmado else "NAO_CONFIRMADO",
            ),
        ),
        Bloqueio(
            id="gbs_risco_endividamento_ebitda",
            descricao="Dívida líquida/EBITDA acima de 4,0",
            confirmado=ebitda_confirmado,
            evidencia=_evidencia_risco(
                dados,
                "dívida líquida/EBITDA > 4,0",
                dados.div_liquida_ebitda,
                "CONFIRMADO" if ebitda_confirmado else "NAO_CONFIRMADO",
            ),
        ),
    )


def _risco_fii(dados: DadosSimplificado) -> Bloqueio:
    """Monta bloqueio grave de FII de tijolo."""
    confirmado = risco_grave_fii_tijolo(dados)
    return Bloqueio(
        id="gbs_risco_fii_tijolo",
        descricao="Risco grave de FII de tijolo",
        confirmado=confirmado,
        evidencia=_evidencia_risco(
            dados,
            "patrimônio/NAV <= 0 ou distribuição sem cobertura por FFO",
            {
                "patrimonio": dados.patrimonio,
                "vpa": dados.vpa,
                "ffo_12m": dados.ffo_12m,
                "dividendos_12m": dados.dividendos_12m,
            },
            "CONFIRMADO" if confirmado else "NAO_CONFIRMADO",
        ),
    )


def bloqueios_risco(
    dados: DadosSimplificado,
    caso: str,
    parametros: ParametrosSimplificados,
) -> tuple[Bloqueio, ...]:
    """Monta bloqueios de risco grave confirmáveis da classe."""
    if caso == "acao_nao_financeira":
        return _riscos_acao(dados, parametros)
    if caso == "fii_tijolo":
        return (_risco_fii(dados),)
    return ()


__all__ = ["bloqueios_risco"]
