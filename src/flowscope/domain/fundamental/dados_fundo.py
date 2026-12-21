"""Campos normalizados de fundos e veículos coletivos."""

from dataclasses import dataclass
from decimal import Decimal

from flowscope.domain.fundamental.dados_base import DadosBase


@dataclass(frozen=True)
class DadosFundo(DadosBase):
    """Campos de FIIs, ETFs, FIAGROs e classes específicas."""

    dy_cobertura_confirmada: bool | None = None
    fcf_recorrente_confirmado: bool | None = None
    resultado_recorrente_negativo_2a: bool | None = None
    capacidade_pagamento_obrigacoes: bool | None = None
    incapacidade_honrar_obrigacoes: bool | None = None
    ffo_12m: Decimal | None = None
    ffo_3m: Decimal | None = None
    p_ffo: Decimal | None = None
    nav_contabil: Decimal | None = None
    nav_ajustado: Decimal | None = None
    provisoes_credito: Decimal | None = None
    haircut_garantia: Decimal | None = None
    haircut_vacancia: Decimal | None = None
    haircut_laudo: Decimal | None = None
    haircut_concentracao: Decimal | None = None
    credito_qualidade: Decimal | None = None
    garantias: Decimal | None = None
    ltv: Decimal | None = None
    concentracao: Decimal | None = None
    inadimplencia: Decimal | None = None
    renegociacao: Decimal | None = None
    indexadores_score: Decimal | None = None
    distribuicoes_cobertura: Decimal | None = None
    alavancagem: Decimal | None = None
    tamanho_liquidez: Decimal | None = None
    gestao_fii: Decimal | None = None
    governanca_fii: Decimal | None = None
    previsibilidade_fii: Decimal | None = None
    vacancia: Decimal | None = None
    qtd_imoveis: int | None = None
    cap_rate: Decimal | None = None
    laudo_atual: bool | None = None
    qualidade_imoveis: Decimal | None = None
    localizacao: Decimal | None = None
    contratos_duracao: Decimal | None = None
    garantias_contratuais: Decimal | None = None
    ffo_consistente: Decimal | None = None
    composicao_fiagro: str | None = None
    safra_clima_commodities: Decimal | None = None
    participacoes_qualidade: Decimal | None = None
    natureza_ativos: Decimal | None = None
    concessoes_contratos: Decimal | None = None
    regulacao: Decimal | None = None
    geracao_caixa_fiinfra: Decimal | None = None
    look_through: bool | None = None
    qualidade_ativos_subjacentes: Decimal | None = None
    concentracao_etf: Decimal | None = None
    custos_administracao: Decimal | None = None
    tracking_error: Decimal | None = None
    tracking_difference: Decimal | None = None
    liquidez_spread_etf: Decimal | None = None
    replicacao_custodia: Decimal | None = None
    governanca_etf: Decimal | None = None
    valuation_agregado: Decimal | None = None
    desconto_nav_etf: Decimal | None = None
    fundamentos_subjacente: bool | None = None
