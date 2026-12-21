"""Adaptador próprio de ``AnaliseFundamental`` para o perfil simplificado."""

from __future__ import annotations

from flowscope.application.fundamental_simplificado import adapter_campos as campos
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.fundamental_simplificado.classification import (
    classificar_economia_simplificada,
)
from flowscope.domain.fundamental_simplificado.models_dados import (
    DadosSimplificado,
)


def _aproximacoes(
    vm_derivado: bool,
    pvp_derivado: bool,
    dy_derivado: bool,
    div_derivado: bool,
    pffo_derivado: bool,
    nav_derivado: bool,
    aprox_ffo: tuple[str, ...],
) -> tuple[str, ...]:
    """Reúne aproximações registradas pelas derivações do adaptador."""
    itens = list(aprox_ffo)
    if vm_derivado:
        itens.append("Valor de mercado derivado de preço × cotas.")
    if pvp_derivado:
        itens.append("P/VP derivado de preço / VP por cota.")
    if dy_derivado:
        itens.append("Dividend Yield derivado de dividendos / preço.")
    if div_derivado:
        itens.append("Dividendos 12m derivados de DY × valor de mercado.")
    if pffo_derivado:
        itens.append("P/FFO derivado de valor de mercado / FFO 12m.")
    if nav_derivado:
        itens.append(
            "NAV ajustado parcial derivado de VP por cota × (1 − vacância)."
        )
    return tuple(dict.fromkeys(itens))


def dados_simplificados_de_analise(
    analise: AnaliseFundamental,
) -> DadosSimplificado:
    """Monta o pacote simplificado a partir de ``AnaliseFundamental``."""
    classe = campos.tipo(analise)
    subtipo = campos.subtipo(analise)
    setor, subsetor = campos.setor_subsetor(analise, classe)
    valor_mercado, vm_derivado = campos.valor_mercado(analise)
    ffo, aprox_ffo = campos.ffo_12m(analise)
    pvp, pvp_derivado = campos.pvp(analise)
    dy, dy_derivado = campos.dy(analise)
    dividendos, div_derivado = campos.dividendos_12m(
        analise, classe, valor_mercado
    )
    p_ffo, pffo_derivado = campos.p_ffo(analise, ffo, valor_mercado)
    nav, nav_derivado = campos.nav_ajustado(analise, subtipo)
    return DadosSimplificado(
        ticker=analise.ticker,
        classe=classe,
        subtipo=subtipo,
        setor=setor,
        subsetor=subsetor,
        classe_economica=classificar_economia_simplificada(setor, subsetor),
        data_referencia=analise.data_referencia,
        preco=analise.cotacao,
        pl=analise.p_l,
        pvp=pvp,
        dy=dy,
        lpa=analise.lpa,
        vpa=analise.vp_cota,
        roe=analise.roe,
        roic=analise.roic,
        liquidez_corrente=analise.liquidez_corrente,
        div_bruta_pl=analise.div_bruta_pl,
        div_liquida_pl=analise.div_liquida_pl,
        div_liquida_ebitda=analise.div_liquida_ebitda,
        margem_operacional=analise.margem_operacional,
        margem_liquida=analise.margem_liquida,
        ebit=analise.ebit,
        receita=analise.receita,
        lucro_liquido=analise.lucro_liquido,
        valor_mercado=valor_mercado,
        volume_medio=analise.volume_medio,
        patrimonio=campos.patrimonio(analise),
        cotas=analise.cotas,
        dividendos_12m=dividendos,
        ffo_12m=ffo,
        ffo_receita_12m=campos.valor_margem(analise, "ffo_receita_12m"),
        p_ffo=p_ffo,
        cap_rate=analise.cap_rate,
        vacancia_media=analise.vacancia_media,
        qtd_imoveis=analise.qtd_imoveis,
        nav_ajustado=nav,
        fontes=campos.fontes(analise),
        limitacoes=tuple(analise.avisos),
        aproximacoes=_aproximacoes(
            vm_derivado,
            pvp_derivado,
            dy_derivado,
            div_derivado,
            pffo_derivado,
            nav_derivado,
            aprox_ffo,
        ),
    )


dados_de_analise_simplificado = dados_simplificados_de_analise

__all__ = [
    "dados_de_analise_simplificado",
    "dados_simplificados_de_analise",
]
