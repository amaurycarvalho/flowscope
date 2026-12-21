"""Adaptador do parser bruto do Fundamentus para o pacote normalizado."""

from datetime import date
from decimal import Decimal

from flowscope.domain.fii.fundamentus import AtivoFundamental
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.infrastructure.fii.fundamentus.provider import FONTE_FUNDAMENTUS

_CEM = Decimal(100)


def _indicador(ativo: AtivoFundamental, *rotulos: str) -> Decimal | None:
    """Retorna o primeiro indicador disponível entre os rótulos."""
    for rotulo in rotulos:
        valor = ativo.indicadores.get(rotulo)
        if valor is not None:
            return valor
    return None


def _demonstrativo(ativo: AtivoFundamental, *rotulos: str) -> Decimal | None:
    """Retorna o primeiro demonstrativo 12m disponível entre os rótulos."""
    for rotulo in rotulos:
        valor = ativo.demonstrativos_12m.get(rotulo)
        if valor is not None:
            return valor
    return None


def _balanco(ativo: AtivoFundamental, *rotulos: str) -> Decimal | None:
    """Retorna o primeiro valor de balanço disponível entre os rótulos."""
    for rotulo in rotulos:
        valor = ativo.balanco.get(rotulo)
        if valor is not None:
            return valor
    return None


def _fracao(valor: Decimal | None) -> Decimal | None:
    """Retorna um percentual reportado (ex.: ``8,16``) como fração (``0,0816``)."""
    return None if valor is None else valor / _CEM


def _razao(numerador: Decimal | None, denominador: Decimal | None) -> Decimal | None:
    """Calcula uma razão apenas com denominador positivo."""
    if numerador is None or denominador is None or denominador <= 0:
        return None
    return numerador / denominador


def _valor_mercado(
    ativo: AtivoFundamental, cotas: Decimal | None
) -> Decimal | None:
    """Calcula valor de mercado apenas com cotação e cotas positivas."""
    if ativo.cotacao is None or cotas is None or cotas <= 0:
        return None
    return ativo.cotacao * cotas


def _margem_operacional(
    ativo: AtivoFundamental, ebit: Decimal | None, receita: Decimal | None
) -> Decimal | None:
    """Obtém margem operacional do indicador ou do demonstrativo."""
    margem = _fracao(_indicador(ativo, "Marg. EBIT"))
    return margem if margem is not None else _razao(ebit, receita)


def _divisao_liquida_pl(
    ativo: AtivoFundamental,
    divida_liquida: Decimal | None,
    patrimonio: Decimal | None,
) -> Decimal | None:
    """Obtém dívida líquida/PL do indicador ou do balanço."""
    indicador = _indicador(ativo, "Dív Líq / Patrim")
    return indicador if indicador is not None else _razao(
        divida_liquida, patrimonio
    )


def adaptar_acao_fundamentus(
    ativo: AtivoFundamental,
    reference_date: date | None = None,
) -> DadosAvaliacao:
    """Retorna um ``AtivoFundamental`` como pacote normalizado com fonte e data."""
    patrimonio = _balanco(ativo, "Patrim. Líq", "Patrim Líquido")
    divida_bruta = _balanco(ativo, "Dív. Bruta")
    divida_liquida = _balanco(ativo, "Dív. Líquida")
    ebit = _demonstrativo(ativo, "EBIT")
    lucro = _demonstrativo(ativo, "Lucro Líquido")
    receita = _demonstrativo(ativo, "Receita", "Receita Líquida")
    rendimentos = _demonstrativo(ativo, "Rend. Distribuído")
    cotas = ativo.cotas_emitidas
    limitacoes = (
        "Séries históricas anuais de 5-10 anos ausentes no Fundamentus.",
        "Fluxo de caixa livre e quantidade histórica de ações ausentes.",
    )
    return DadosAvaliacao(
        ticker=ativo.ticker,
        tipo="ACAO" if ativo.discriminador != "fii" else "FII",
        subtipo=ativo.especie or "",
        setor=ativo.setor,
        subsetor=ativo.subsetor,
        segmento=ativo.segmento,
        data_referencia=reference_date or ativo.data_ultima_cotacao,
        preco=ativo.cotacao,
        pl=_indicador(ativo, "P/L"),
        pvp=_indicador(ativo, "P/VP"),
        dy=_fracao(_indicador(ativo, "Div. Yield")),
        lpa=_indicador(ativo, "LPA"),
        vpa=_indicador(ativo, "VPA", "VP/Cota"),
        roe=_fracao(_indicador(ativo, "ROE")),
        roic=_fracao(_indicador(ativo, "ROIC")),
        liquidez_corrente=_indicador(ativo, "Liquidez Corr"),
        div_bruta_pl=_razao(divida_bruta, patrimonio),
        div_liquida_pl=_divisao_liquida_pl(ativo, divida_liquida, patrimonio),
        div_liquida_ebitda=_razao(divida_liquida, ebit),
        margem_bruta=_fracao(_indicador(ativo, "Marg. Bruta")),
        margem_operacional=_margem_operacional(ativo, ebit, receita),
        margem_liquida=_fracao(_indicador(ativo, "Marg. Líquida")),
        ebit=ebit,
        receita=receita,
        lucro_liquido=lucro,
        valor_mercado=_valor_mercado(ativo, cotas),
        volume_medio=ativo.volume_medio_2m,
        patrimonio=patrimonio,
        cotas=cotas,
        dividendos_12m=rendimentos,
        ev_ebit=_indicador(ativo, "EV / EBIT"),
        ffo_12m=_demonstrativo(ativo, "FFO"),
        nav_contabil=patrimonio,
        fontes=(FONTE_FUNDAMENTUS,),
        data_fontes={
            "preco": ativo.data_ultima_cotacao or reference_date or date.min
        },
        limitacoes=limitacoes,
        extras={
            "indicadores": dict(ativo.indicadores),
            "balanco": dict(ativo.balanco),
            "demonstrativos_12m": dict(ativo.demonstrativos_12m),
            "raw": dict(ativo.raw),
        },
    )
