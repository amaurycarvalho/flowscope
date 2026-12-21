"""Aproximações, limitações e validade temporal do perfil simplificado."""

from __future__ import annotations

from datetime import datetime

from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.decision import CONFIANCA_MEDIA
from flowscope.domain.fundamental_simplificado.models_dados import (
    DadosSimplificado,
)


def _aproximacoes_acoes(
    dados: DadosSimplificado, filosofia: Filosofia
) -> list[str]:
    """Lista aproximações materiais usadas em ação não financeira."""
    itens = [
        (
            "Condição operacional corrente (EBIT, lucro e receita) usada como "
            "proxy de resiliência, não de estabilidade histórica."
        )
    ]
    if dados.div_liquida_pl is None and dados.div_bruta_pl is not None:
        itens.append(
            "Endividamento usa dívida bruta/PL como fallback da dívida líquida/PL."
        )
    if filosofia is Filosofia.GRAHAM:
        itens.append(
            "DY coberto avaliado pelo lucro corrente e dividendos 12m, sem "
            "histórico de dividendos."
        )
    else:
        itens.append(
            "Valor estimado = LPA / taxa exigida (proxy de capitalização de "
            "lucro, não DCF nem valor intrínseco completo); risco de LPA "
            "corrente atípico."
        )
        itens.append(
            "ROIC comparado à referência simplificada de 12% sem WACC; não "
            "comprova retorno acima do custo de capital."
        )
    return itens


def _limitacoes_acoes(dados: DadosSimplificado) -> list[str]:
    """Lista limitações estruturais de ação não financeira."""
    itens = [
        (
            "Séries históricas anuais, conversão de lucro em caixa, "
            "crescimento, previsibilidade e critérios qualitativos ausentes "
            "no perfil simplificado."
        )
    ]
    if dados.div_liquida_pl is None and dados.div_bruta_pl is not None:
        itens.append("Endividamento avaliado por dívida bruta/PL (fallback).")
    return itens


def _aproximacoes_fii() -> list[str]:
    """Lista aproximações materiais do FII de tijolo."""
    return [
        (
            "NAV ajustado parcial calculado apenas com haircut de vacância, "
            "não valor justo completo dos imóveis."
        ),
        (
            "Cap rate e quantidade de imóveis são aproximações; cap rate alto "
            "pode refletir risco e não é avaliação do imóvel."
        ),
    ]


def _limitacoes_fii() -> list[str]:
    """Lista limitações imobiliárias obrigatórias do FII de tijolo."""
    return [
        "Qualidade e localização dos imóveis não avaliadas no perfil simplificado.",
        "Laudos e conservação dos imóveis não avaliados no perfil simplificado.",
        (
            "Concentração por imóvel, locatário, região ou setor não avaliada "
            "no perfil simplificado."
        ),
        (
            "Duração e qualidade dos contratos, garantias e riscos contratuais "
            "não avaliados no perfil simplificado."
        ),
        "Governança e gestão do fundo não avaliadas no perfil simplificado.",
        "NAV ajustado é parcial e não representa valor justo completo dos imóveis.",
    ]


def _limitacoes_classe(caso: str) -> list[str]:
    """Retorna limitações específicas das classes inconclusivas."""
    mapa = {
        "bdr": (
            "BDR sem fundamentos da empresa subjacente; indicadores locais não "
            "substituem fundamentos da emissora."
        ),
        "acao_financeira": (
            "Banco/seguradora sem indicadores regulatórios/setoriais essenciais; "
            "liquidez corrente e dívida/EBITDA industrial não aplicáveis."
        ),
        "fii_papel": (
            "FII de papel sem crédito, garantias, LTV, inadimplência, "
            "concentração e renegociação; P/VP, P/FFO e DY não substituem."
        ),
        "fii_hibrido": (
            "Composição ponderada da carteira desconhecida; não avaliado como "
            "papel ou tijolo."
        ),
        "fiagro": "Composição predominante e riscos dos ativos subjacentes ausentes.",
        "fiinfra": (
            "Dados de concessões/contratos, regulação, geração de caixa e "
            "alavancagem específicos ausentes; não reutiliza FII imobiliário."
        ),
        "etf": (
            "ETF sem look-through; custos, liquidez e tracking, se avaliados, "
            "são análise do veículo, não avaliação Graham/Buffett."
        ),
        "fii_desconhecido": "Subtipo de FII desconhecido; sem critérios aplicáveis.",
        "desconhecido": "Classe desconhecida sem critérios aplicáveis.",
    }
    mensagem = mapa.get(caso)
    return [mensagem] if mensagem else []


def aproximacoes_limitacoes(
    dados: DadosSimplificado, filosofia: Filosofia, caso: str
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Retorna aproximações, limitações e tetos de confiança do caso."""
    if caso == "acao_nao_financeira":
        aproximacoes = _aproximacoes_acoes(dados, filosofia)
        limitacoes = _limitacoes_acoes(dados)
        return (
            tuple(dict.fromkeys((*dados.aproximacoes, *aproximacoes))),
            tuple(dict.fromkeys((*dados.limitacoes, *limitacoes))),
            (CONFIANCA_MEDIA,),
        )
    if caso == "fii_tijolo":
        aproximacoes = _aproximacoes_fii()
        limitacoes = _limitacoes_fii()
        return (
            tuple(dict.fromkeys((*dados.aproximacoes, *aproximacoes))),
            tuple(dict.fromkeys((*dados.limitacoes, *limitacoes))),
            (CONFIANCA_MEDIA,),
        )
    limitacoes = _limitacoes_classe(caso)
    return (
        tuple(dados.aproximacoes),
        tuple(dict.fromkeys((*dados.limitacoes, *limitacoes))),
        (),
    )


def dados_desatualizados(
    dados: DadosSimplificado,
    data_avaliacao: datetime,
    parametros: ParametrosSimplificados,
) -> bool:
    """Indica data de referência ausente ou fora da janela de validade."""
    if dados.data_referencia is None:
        return True
    return (
        data_avaliacao.date() - dados.data_referencia
    ).days > parametros.validade_dias


__all__ = ["aproximacoes_limitacoes", "dados_desatualizados"]
