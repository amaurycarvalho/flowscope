"""Bloqueios estruturais de continuidade, dívida e deterioração."""


from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    Bloqueio,
    ClasseEconomica,
    EvidenciaAvaliacao,
    ParametrosGB,
)


def _evidencia_bloqueio(
    dados: DadosAvaliacao, formula: str, valor: object, resultado: str
) -> EvidenciaAvaliacao:
    """Monta evidência simples para bloqueios."""
    return EvidenciaAvaliacao(
        criterio="bloqueio",
        formula=formula,
        valor_observado=valor,
        data_referencia=dados.data_referencia,
        fontes=dados.fontes,
        resultado_regra=resultado,
    )

def _bloqueio_continuidade(dados: DadosAvaliacao) -> Bloqueio:
    """Avalia bloqueio de continuidade/insolvência."""
    patrimonio = (
        dados.patrimonio
        if dados.patrimonio is not None
        else dados.nav_contabil
    )
    confirmado = (
        (patrimonio is not None and patrimonio <= 0)
        or dados.incapacidade_honrar_obrigacoes is True
        or dados.capacidade_pagamento_obrigacoes is False
    )
    return Bloqueio(
        id="continuidade",
        descricao="Continuidade/insolvência",
        confirmado=confirmado,
        evidencia=_evidencia_bloqueio(
            dados,
            "patrimônio líquido <= 0 ou incapacidade de honrar obrigações",
            patrimonio,
            "CONFIRMADO" if confirmado else "NAO_CONFIRMADO",
        ),
    )

def _bloqueio_endividamento(
    dados: DadosAvaliacao, parametros: ParametrosGB
) -> Bloqueio:
    """Avalia endividamento incompatível em não financeiras."""
    economia = dados.economia()
    aplicavel = (
        dados.classe in ("ACAO", "BDR")
        and economia
        not in (
            ClasseEconomica.BANCO,
            ClasseEconomica.SEGURADORA,
        )
    ) or dados.classe == "FII"
    if not aplicavel:
        return Bloqueio(
            id="endividamento",
            descricao="Endividamento incompatível",
            aplicavel=False,
            justificativa="Não aplicável à natureza econômica do ativo.",
        )
    confirmado = (
        dados.div_liquida_pl is not None
        and dados.div_liquida_pl > parametros.divida_liquida_pl_maxima
    ) or (
        dados.div_liquida_ebitda is not None
        and dados.div_liquida_ebitda > parametros.divida_liquida_ebitda_maxima
    )
    return Bloqueio(
        id="endividamento",
        descricao="Endividamento incompatível",
        confirmado=confirmado,
        evidencia=_evidencia_bloqueio(
            dados,
            "dívida líquida/PL e dívida líquida/EBITDA",
            {
                "div_liquida_pl": dados.div_liquida_pl,
                "div_liquida_ebitda": dados.div_liquida_ebitda,
            },
            "CONFIRMADO" if confirmado else "NAO_CONFIRMADO",
        ),
    )

def _bloqueio_deterioracao(dados: DadosAvaliacao) -> Bloqueio:
    """Avalia deterioração grave somente com evidência de recorrência."""
    confirmado = dados.resultado_recorrente_negativo_2a is True
    return Bloqueio(
        id="deterioracao",
        descricao="Deterioração grave de resultados",
        confirmado=confirmado,
        evidencia=_evidencia_bloqueio(
            dados,
            "resultado recorrente negativo em 2 exercícios consecutivos",
            dados.resultado_recorrente_negativo_2a,
            "CONFIRMADO" if confirmado else "SEM_EVIDENCIA",
        ),
    )
