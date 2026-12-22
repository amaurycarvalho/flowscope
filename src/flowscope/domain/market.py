"""Modelos de domínio do mercado de ativos persistido localmente."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

#: Domínio de cutover da persistência de mercado.
DOMINIO_MERCADO = "mercado"

#: Tipos de alias de instrumento suportados pelo registro.
TIPO_ALIAS_TICKER = "ticker"
TIPO_ALIAS_TICKER_RAIZ = "ticker_raiz"
TIPO_ALIAS_ID_FNET = "id_fnet"
TIPO_ALIAS_ID_FNET_PRINCIPAL = "id_fnet_principal"
TIPO_ALIAS_CNPJ = "cnpj"
TIPO_ALIAS_ISIN = "isin"
TIPO_ALIAS_CODE_CVM = "code_cvm"
TIPO_ALIAS_TIPO_BDR = "tipo_bdr"
TIPO_ALIAS_NOME_EXIBICAO = "nome_exibicao"
TIPO_ALIAS_NOME_NEGOCIACAO = "nome_negociacao"
TIPO_ALIAS_TIPO_FUNDO = "tipo_fundo"
TIPO_ALIAS_TIPO_NEGOCIACAO = "tipo_negociacao"

#: Prioridade configurada das fontes de provento (menor valor = maior prioridade).
PRIORIDADES_FONTE_PROVENTO: dict[str, int] = {
    "B3": 1,
    "CVM": 2,
    "FUNDAMENTUS": 3,
    "BDR": 4,
}


@dataclass(frozen=True)
class Instrumento:
    """Instrumento persistido com chave substituta e atributos próprios."""

    id: int | None = None
    categoria: str | None = None
    mercado: str | None = None
    criado_em: str = ""
    atualizado_em: str = ""


@dataclass(frozen=True)
class IdentidadeFundo:
    """Identidade persistida de fundo resolvida a partir de aliases."""

    ticker: str
    id_fnet: str
    primary_id: str | None
    name: str
    trading_name: str | None
    cnpj: str | None
    type_fund: str | None
    updated_at: str


@dataclass(frozen=True)
class AliasInstrumento:
    """Alias histórico de um instrumento com proveniência e vigência."""

    instrumento_id: int
    tipo: str
    valor: str
    fonte: str = ""
    observado_em: str = ""
    vigente_desde: str | None = None
    vigente_ate: str | None = None


@dataclass(frozen=True)
class ArquivoMercadoB3:
    """Proveniência de um arquivo consolidado da B3."""

    id: int | None = None
    data_pregao: date | None = None
    caminho_relativo: str = ""
    hash_sha256: str = ""
    import_run_id: int | None = None
    processado_em: str = ""
    divergencia: bool = False


@dataclass(frozen=True)
class CarteiraItem:
    """Item de uma carteira de índice persistida."""

    ticker: str
    qtd_teorica: int | None = None
    participacao: Decimal | None = None


@dataclass(frozen=True)
class SnapshotCarteira:
    """Snapshot observado de uma carteira de índice."""

    id: int
    indice: str
    observado_em: str
    data_referencia: date | None
    hash_conteudo: str
    itens: tuple[CarteiraItem, ...] = ()


@dataclass(frozen=True)
class ListagemFundosItem:
    """Item de um snapshot de listagem de fundos."""

    acronym: str
    id_primario: str | None = None
    fund_name: str | None = None
    trading_name: str | None = None
    instrumento_id: int | None = None


@dataclass(frozen=True)
class SnapshotListagem:
    """Snapshot observado da listagem de fundos de um tipo."""

    id: int
    tipo_fundo: str
    total_records: int
    completa: bool
    observado_em: str
    hash_conteudo: str
    itens: tuple[ListagemFundosItem, ...] = ()


@dataclass(frozen=True)
class ShortInterestRegistro:
    """Saldo de ações alugadas de um instrumento em uma data de referência."""

    ticker: str
    data_referencia: date
    acoes_alugadas: int
    instrumento_id: int | None = None
    isin: str | None = None
    empresa: str | None = None
    tipo: str | None = None
    mercado: str | None = None
    fonte: str = "B3"


@dataclass(frozen=True)
class ProventoEvidencia:
    """Evidência de fonte documental de um provento."""

    id: int | None = None
    fonte: str = ""
    prioridade: int = 99
    documento_relativo: str | None = None
    documento_id: str | None = None
    url: str | None = None
    extraido_em: str = ""


@dataclass(frozen=True)
class ProventoRegistro:
    """Provento estruturado persistido com proveniência documental."""

    id: int | None = None
    instrumento_id: int | None = None
    ticker: str = ""
    chave_natural: str = ""
    hash_conteudo: str = ""
    tipo: str = ""
    data_base: date | None = None
    data_pagamento: date | None = None
    data_informacao: date | None = None
    valor_por_unidade: Decimal = Decimal(0)
    valor_por_unidade_literal: str = ""
    periodo_referencia: str = ""
    isento_ir: bool = False
    ano_referencia: int | None = None
    nota_isencao: str | None = None
    codigo_isin: str | None = None
    codigo_negociacao: str | None = None
    entidade_nome: str | None = None
    entidade_cnpj: str | None = None
    entidade_nome_administrador: str | None = None
    entidade_cnpj_administrador: str | None = None
    entidade_responsavel: str | None = None
    entidade_telefone: str | None = None
    fonte_principal: str = ""
    prioridade: int = 99
    evidencias: tuple[ProventoEvidencia, ...] = field(default_factory=tuple)


__all__ = [
    "DOMINIO_MERCADO",
    "PRIORIDADES_FONTE_PROVENTO",
    "TIPO_ALIAS_CNPJ",
    "TIPO_ALIAS_CODE_CVM",
    "TIPO_ALIAS_ID_FNET",
    "TIPO_ALIAS_ID_FNET_PRINCIPAL",
    "TIPO_ALIAS_ISIN",
    "TIPO_ALIAS_NOME_EXIBICAO",
    "TIPO_ALIAS_NOME_NEGOCIACAO",
    "TIPO_ALIAS_TICKER",
    "TIPO_ALIAS_TICKER_RAIZ",
    "TIPO_ALIAS_TIPO_BDR",
    "TIPO_ALIAS_TIPO_FUNDO",
    "TIPO_ALIAS_TIPO_NEGOCIACAO",
    "AliasInstrumento",
    "ArquivoMercadoB3",
    "CarteiraItem",
    "IdentidadeFundo",
    "Instrumento",
    "ListagemFundosItem",
    "ProventoEvidencia",
    "ProventoRegistro",
    "ShortInterestRegistro",
    "SnapshotCarteira",
    "SnapshotListagem",
]
