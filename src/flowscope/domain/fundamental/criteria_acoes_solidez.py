"""Critérios de solidez financeira de ações e BDRs."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_acoes_comuns import (
    _PONTOS_DIVIDA_BRUTA,
    _PONTOS_LIQUIDEZ,
    _decimal_extra,
    _subescore,
)
from flowscope.domain.fundamental.criteria_common import montar_resultado, sem_dados
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    ClasseEconomica,
    EstadoCriterio,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import media_disponiveis


def _criterio_solidez(
    dados: DadosAvaliacao, catalogo: CatalogoGB, economia: ClasseEconomica
) -> ResultadoCriterio:
    """Avalia solidez financeira com ajuste para financeiras."""
    if economia is ClasseEconomica.BANCO:
        return _solidez_banco(dados, catalogo)
    if economia is ClasseEconomica.SEGURADORA:
        return _solidez_seguradora(dados, catalogo)
    escore_liq = _subescore(dados.liquidez_corrente, _PONTOS_LIQUIDEZ)
    escore_divida = _subescore(dados.div_bruta_pl, _PONTOS_DIVIDA_BRUTA)
    if escore_liq is None and escore_divida is None:
        return sem_dados(
            "g_solidez",
            dados,
            motivo="Liquidez corrente e dívida bruta/PL ausentes.",
            catalogo=catalogo,
        )
    escore = media_disponiveis((escore_liq, escore_divida))
    return montar_resultado(
        "g_solidez",
        estado=EstadoCriterio.AVALIADO,
        escore=escore,
        dados=dados,
        valor_observado={
            "liquidez_corrente": dados.liquidez_corrente,
            "div_bruta_pl": dados.div_bruta_pl,
        },
        resultado_regra="Média dos subitens de liquidez e dívida disponíveis.",
        catalogo=catalogo,
    )

def _solidez_banco(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia solidez de banco por capital regulatório e qualidade da carteira."""
    capital = _decimal_extra(dados, "capital_regulatorio")
    carteira = _decimal_extra(dados, "qualidade_carteira_credito")
    if capital is None and carteira is None:
        return sem_dados(
            "g_solidez",
            dados,
            motivo="Dados regulatórios bancários insuficientes.",
            catalogo=catalogo,
        )
    partes = (
        _subescore(
            capital,
            (
                (Decimal("0.04"), Decimal(0)),
                (Decimal("0.08"), Decimal(60)),
                (Decimal("0.12"), Decimal(100)),
                (Decimal(1), Decimal(100)),
            ),
        ),
        carteira,
    )
    return montar_resultado(
        "g_solidez",
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis(partes),
        dados=dados,
        valor_observado={"capital_regulatorio": capital, "carteira": carteira},
        resultado_regra="Capital regulatório e qualidade da carteira.",
        catalogo=catalogo,
    )

def _solidez_seguradora(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia solidez de seguradora por solvência e reservas."""
    solvencia = _decimal_extra(dados, "solvencia_regulatoria")
    reservas = _decimal_extra(dados, "reservas_tecnicas")
    if solvencia is None and reservas is None:
        return sem_dados(
            "g_solidez",
            dados,
            motivo="Dados regulatórios de seguradora insuficientes.",
            catalogo=catalogo,
        )
    escore_solvencia = _subescore(
        solvencia,
        (
            (Decimal(1), Decimal(0)),
            (Decimal("1.5"), Decimal(60)),
            (Decimal(2), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
    )
    return montar_resultado(
        "g_solidez",
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((escore_solvencia, reservas)),
        dados=dados,
        valor_observado={"solvencia": solvencia, "reservas": reservas},
        resultado_regra="Solvência regulatória e reservas técnicas.",
        catalogo=catalogo,
    )
