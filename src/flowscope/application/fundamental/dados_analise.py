"""Conversão de análises já coletadas para o pacote de avaliação."""

from flowscope.application.fundamental import dados_analise_derivados as derivar
from flowscope.application.fundamental import dados_analise_limitacoes as limites
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.fundamental.dados import DadosAvaliacao


def dados_de_analise_fundamental(analise: AnaliseFundamental) -> DadosAvaliacao:
    """Monta o pacote normalizado a partir de uma ``AnaliseFundamental``."""
    subtipo = derivar.subtipo(analise)
    tipo = derivar.tipo_avaliacao(analise)
    setor, subsetor = derivar.setor_subsetor(analise, tipo)
    extras: dict[str, object] = {
        "classificacao_fonte": analise.classificacao.fonte.value
    }
    if tipo in ("ACAO", "BDR"):
        extras["proxy_corrente"] = True
    return DadosAvaliacao(
        ticker=analise.ticker,
        tipo=tipo,
        subtipo=subtipo,
        setor=setor,
        subsetor=subsetor,
        data_referencia=analise.data_referencia,
        preco=analise.cotacao,
        pl=analise.p_l,
        pvp=derivar.p_vp(analise),
        dy=derivar.dy(analise),
        dy_cobertura_confirmada=derivar.dy_cobertura(analise),
        lpa=analise.lpa,
        vpa=analise.vp_cota,
        roe=analise.roe,
        roic=analise.roic,
        liquidez_corrente=analise.liquidez_corrente,
        div_bruta_pl=analise.div_bruta_pl,
        div_liquida_pl=analise.div_liquida_pl,
        div_liquida_ebitda=analise.div_liquida_ebitda,
        margem_bruta=analise.margem_bruta,
        margem_operacional=analise.margem_operacional,
        margem_liquida=analise.margem_liquida,
        ebit=analise.ebit,
        receita=analise.receita,
        lucro_liquido=analise.lucro_liquido,
        volume_medio=analise.volume_medio,
        ev_ebit=analise.ev_ebit,
        valor_mercado=derivar.valor_mercado(analise),
        patrimonio=analise.patrimonio,
        cotas=analise.cotas,
        dividendos_12m=(
            analise.dividendos_12m_por_cota * analise.cotas
            if analise.dividendos_12m_por_cota is not None
            and analise.cotas is not None
            else None
        ),
        p_ffo=(
            analise.metricas.p_ffo
            if analise.metricas is not None
            else None
        ),
        ffo_12m=None,
        nav_contabil=analise.vp_cota,
        vacancia=analise.vacancia_media,
        haircut_vacancia=derivar.haircut_vacancia(analise, subtipo),
        qtd_imoveis=analise.qtd_imoveis,
        cap_rate=analise.cap_rate,
        distribuicoes_cobertura=derivar.cobertura_ffo(analise, subtipo),
        valor_intrinseco=derivar.valor_intrinseco(analise, tipo),
        limitacoes=limites.limitacoes(analise, subtipo, tipo),
        extras=extras,
    )
