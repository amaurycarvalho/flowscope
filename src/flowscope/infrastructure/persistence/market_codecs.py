"""Mapeadores linha-modelo do domínio de mercado.

Reconstroem os modelos de domínio usados pelos consumidores atuais a partir
das linhas persistidas, usando sempre o codec decimal central.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from flowscope.domain.entities import TradeDay
from flowscope.domain.fii.dividends import DividendoConsolidado
from flowscope.domain.index_history import IndexClose
from flowscope.domain.market import IdentidadeFundo
from flowscope.domain.value_objects import Price, Ticker, Volume
from flowscope.infrastructure.b3.fund_identity_store import FundIdentityRecord
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec

#: Ordem esperada das colunas da consulta de ``TradeDay``.
TRADE_DAY_COLUMNS: tuple[str, ...] = (
    "data_pregao",
    "ticker",
    "segmento",
    "preco_minimo",
    "preco_maximo",
    "preco_medio",
    "preco_ultimo",
    "qtd_negocios",
    "volume_financeiro",
    "qtd_instrumentos",
)

#: Ordem esperada das colunas da consulta de ``IndexClose``.
INDEX_CLOSE_COLUMNS: tuple[str, ...] = ("data", "fechamento")


def trade_day_de_linha(linha: Sequence[object], codec: DecimalCodec) -> TradeDay:
    """Reconstrói ``TradeDay`` a partir de uma linha na ordem documentada."""
    data, ticker, segmento = linha[0], linha[1], linha[2]
    return TradeDay(
        date=date.fromisoformat(str(data)),
        ticker=Ticker(str(ticker)),
        segment=segmento_valido(segmento),
        min_price=Price(codec.decode("cotacao_diaria", "preco_minimo", linha[3])),
        max_price=Price(codec.decode("cotacao_diaria", "preco_maximo", linha[4])),
        avg_price=Price(codec.decode("cotacao_diaria", "preco_medio", linha[5])),
        last_price=Price(codec.decode("cotacao_diaria", "preco_ultimo", linha[6])),
        trades_qty=Volume(int(codec.decode("cotacao_diaria", "qtd_negocios", linha[7]))),
        fin_vol=codec.decode("cotacao_diaria", "volume_financeiro", linha[8]),
        fin_instr_qty=int(
            codec.decode("cotacao_diaria", "qtd_instrumentos", linha[9])
        ),
    )


def segmento_valido(valor: object) -> str:
    """Normaliza o segmento textual persistido."""
    return str(valor)


def index_close_de_linha(
    linha: Sequence[object], codec: DecimalCodec
) -> IndexClose:
    """Reconstrói ``IndexClose`` a partir de uma linha ``(data, fechamento)``."""
    return IndexClose(
        date=date.fromisoformat(str(linha[0])),
        close=codec.decode("indice_fechamento", "fechamento", linha[1]),
    )


def dividendo_consolidado_de_linha(
    linha: Sequence[object], codec: DecimalCodec
) -> DividendoConsolidado:
    """Reconstrói ``DividendoConsolidado`` a partir de linha de provento."""
    data_base = linha[0]
    valor = codec.decode("provento", "valor_por_unidade", linha[1])
    fonte = str(linha[2] or "")
    return DividendoConsolidado(
        data_base=date.fromisoformat(str(data_base)) if data_base else None,
        valor=valor,
        fonte=fonte,
    )


def identidade_fundo_de_aliases(
    *,
    ticker: str,
    aliases: Mapping[str, str],
    updated_at: str = "",
) -> IdentidadeFundo | None:
    """Reconstrói a identidade de fundo a partir dos aliases ativos.

    Retorna ``None`` se o alias obrigatório ``id_fnet`` estiver ausente,
    preservando a tolerância a registro incompleto.
    """
    id_fnet = aliases.get("id_fnet")
    if not id_fnet:
        return None
    return IdentidadeFundo(
        ticker=ticker.strip().upper(),
        id_fnet=id_fnet,
        primary_id=aliases.get("id_fnet_principal"),
        name=aliases.get("nome_exibicao") or "",
        trading_name=aliases.get("nome_negociacao"),
        cnpj=aliases.get("cnpj"),
        type_fund=aliases.get("tipo_fundo"),
        updated_at=updated_at,
    )


def fund_identity_record_de_linha(
    *,
    ticker: str,
    aliases: Mapping[str, str],
    updated_at: str = "",
) -> FundIdentityRecord | None:
    """Reconstrói ``FundIdentityRecord`` a partir dos aliases persistidos."""
    identidade = identidade_fundo_de_aliases(
        ticker=ticker, aliases=aliases, updated_at=updated_at
    )
    if identidade is None:
        return None
    return FundIdentityRecord(
        ticker=identidade.ticker,
        id_fnet=identidade.id_fnet,
        primary_id=identidade.primary_id,
        name=identidade.name,
        trading_name=identidade.trading_name,
        cnpj=identidade.cnpj,
        type_fund=identidade.type_fund,
        updated_at=identidade.updated_at,
    )


__all__ = [
    "INDEX_CLOSE_COLUMNS",
    "TRADE_DAY_COLUMNS",
    "dividendo_consolidado_de_linha",
    "fund_identity_record_de_linha",
    "identidade_fundo_de_aliases",
    "index_close_de_linha",
    "segmento_valido",
    "trade_day_de_linha",
]
