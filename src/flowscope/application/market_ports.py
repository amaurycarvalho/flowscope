"""Portas orientadas ao domínio de mercado na camada de aplicação.

As portas não conhecem SQLite: expõem operações de identidade/aliases,
cotações e disponibilidade de datas, carteiras/listagens, fechamentos de
índice, short interest e proventos estruturados. As implementações SQLite ficam
em ``infrastructure/persistence``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Protocol, runtime_checkable

from flowscope.domain.entities import TradeDay
from flowscope.domain.fii.dividends import DividendoConsolidado
from flowscope.domain.index_history import IndexClose
from flowscope.domain.market import (
    AliasInstrumento,
    ArquivoMercadoB3,
    CarteiraItem,
    IdentidadeFundo,
    ProventoRegistro,
    ShortInterestRegistro,
    SnapshotCarteira,
    SnapshotListagem,
)

VALOR_FONTE_LEGADO = "legacy"
VALOR_FONTE_SQLITE = "sqlite"


@runtime_checkable
class MarketSourceGate(Protocol):
    """Gate que informa a fonte ativa do domínio de mercado."""

    def active_source(self: MarketSourceGate, domain: str) -> str:
        """Retorna ``legacy`` antes do cutover ou ``sqlite`` depois."""
        ...


@runtime_checkable
class MarketIdentityPort(Protocol):
    """Operações de identidade de instrumentos e aliases."""

    def resolver_instrumento(
        self: MarketIdentityPort, tipo: str, valor: str
    ) -> int | None:
        """Retorna o id substituto do alias ativo, ou ``None``."""
        ...

    def obter_aliases(
        self: MarketIdentityPort, ticker: str
    ) -> tuple[AliasInstrumento, ...]:
        """Retorna todos os aliases (inclusive históricos) do ticker."""
        ...

    def obter_identidade_fundo(
        self: MarketIdentityPort, ticker: str
    ) -> IdentidadeFundo | None:
        """Reconstrói a identidade persistida de um fundo pelo ticker."""
        ...

    def salvar_identidade_fundo(
        self: MarketIdentityPort,
        ticker: str,
        *,
        id_fnet: str,
        primary_id: str | None = None,
        name: str = "",
        trading_name: str | None = None,
        cnpj: str | None = None,
        type_fund: str | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Grava/atualiza a identidade do fundo e seus aliases com vigência."""
        ...

    def salvar_aliases(
        self: MarketIdentityPort,
        ticker: str,
        aliases: Mapping[str, str],
        *,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Grava aliases adicionais (codeCVM, ISIN, CNPJ, nome) do ticker."""
        ...


@runtime_checkable
class MarketQuotesPort(Protocol):
    """Cotações normalizadas, proveniência e disponibilidade de datas."""

    def salvar_arquivo(
        self: MarketQuotesPort,
        *,
        data_pregao: date,
        caminho_relativo: str,
        hash_sha256: str,
        import_run_id: int | None = None,
        processado_em: str | None = None,
    ) -> ArquivoMercadoB3:
        """Registra a proveniência de um arquivo consolidado da B3."""
        ...

    def salvar_cotacao(
        self: MarketQuotesPort,
        trade: TradeDay,
        *,
        arquivo_id: int | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> str:
        """Grava uma cotação e retorna inserted/updated/ignored."""
        ...

    def obter_cotacoes(
        self: MarketQuotesPort,
        inicio: date,
        fim: date,
        tickers: Sequence[str] | None = None,
    ) -> list[TradeDay]:
        """Retorna as negociações persistidas no intervalo inclusivo."""
        ...

    def datas_disponiveis(
        self: MarketQuotesPort,
        inicio: date | None = None,
        fim: date | None = None,
    ) -> list[date]:
        """Lista as datas de negociação com cotações persistidas."""
        ...

    def possui_dados(self: MarketQuotesPort, data: date) -> bool:
        """Indica se existe cotação persistida para a data."""
        ...

    def obter_ultima_cotacao(
        self: MarketQuotesPort, ticker: str, reference_date: date
    ) -> TradeDay | None:
        """Retorna a última cotação do ticker até a data de referência."""
        ...

    def obter_extremos(
        self: MarketQuotesPort, ticker: str, inicio: date, fim: date
    ) -> tuple[Decimal, Decimal] | None:
        """Retorna ``(mínimo, máximo)`` válidos no intervalo fechado."""
        ...

    def obter_proveniencia(
        self: MarketQuotesPort, data_pregao: date
    ) -> tuple[ArquivoMercadoB3, ...]:
        """Retorna os arquivos registrados para a data de pregão."""
        ...


@runtime_checkable
class MarketIndexPort(Protocol):
    """Carteiras, listagens de fundos e fechamentos de índice."""

    def salvar_snapshot_carteira(
        self: MarketIndexPort,
        indice: str,
        itens: Sequence[CarteiraItem | str],
        *,
        observado_em: str | None = None,
        data_referencia: date | None = None,
        fonte: str = "B3",
    ) -> tuple[int, bool]:
        """Grava um snapshot quando o conteúdo muda; retorna (id, criado)."""
        ...

    def obter_snapshot_carteira(
        self: MarketIndexPort, indice: str
    ) -> SnapshotCarteira | None:
        """Retorna o snapshot válido mais recente do índice."""
        ...

    def obter_carteira_corrente(self: MarketIndexPort, indice: str) -> list[str]:
        """Retorna os tickers do snapshot corrente do índice."""
        ...

    def salvar_listagem_fundos(
        self: MarketIndexPort,
        tipo_fundo: str,
        fundos: Sequence[Mapping[str, object]],
        *,
        completa: bool,
        total_records: int,
        observado_em: str | None = None,
        fonte: str = "B3",
    ) -> tuple[int, bool]:
        """Grava um snapshot de listagem de fundos."""
        ...

    def obter_listagem_vigente(
        self: MarketIndexPort, tipo_fundo: str
    ) -> SnapshotListagem | None:
        """Retorna a última listagem completa vigente, se houver."""
        ...

    def salvar_fechamentos(
        self: MarketIndexPort,
        indice: str,
        fechamentos: Sequence[IndexClose],
        *,
        ano_atual: int | None = None,
    ) -> dict[str, int]:
        """Grava fechamentos respeitando imutabilidade de anos anteriores."""
        ...

    def obter_fechamentos(
        self: MarketIndexPort, indice: str, inicio: date, fim: date
    ) -> list[IndexClose]:
        """Retorna a série do índice no intervalo inclusivo."""
        ...

    def anos_fechamentos(self: MarketIndexPort, indice: str) -> list[int]:
        """Retorna os anos com fechamentos persistidos para o índice."""
        ...


@runtime_checkable
class MarketShortInterestPort(Protocol):
    """Saldos de ações alugadas por instrumento e data."""

    def salvar_saldos(
        self: MarketShortInterestPort,
        data_referencia: date,
        saldos: Mapping[str, int | Decimal],
        *,
        enriquecimento: Mapping[str, Mapping[str, object]] | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> dict[str, int]:
        """Grava os saldos e enriquece aliases quando informado."""
        ...

    def obter_registro(
        self: MarketShortInterestPort, ticker: str, data_referencia: date
    ) -> ShortInterestRegistro | None:
        """Retorna o saldo exato do ticker na data."""
        ...

    def obter_mapa(
        self: MarketShortInterestPort, data_referencia: date
    ) -> dict[str, ShortInterestRegistro]:
        """Retorna todos os saldos persistidos da data."""
        ...

    def datas_referencia_disponiveis(
        self: MarketShortInterestPort,
    ) -> list[date]:
        """Lista datas de referência com saldos persistidos."""
        ...

    def datas_disponiveis(self: MarketShortInterestPort) -> list[date]:
        """Alias de leitura para as datas de referência persistidas."""
        ...


@runtime_checkable
class MarketProventosPort(Protocol):
    """Proventos estruturados e evidências documentais."""

    def salvar_provento(
        self: MarketProventosPort,
        ticker: str,
        *,
        tipo: str,
        valor_por_unidade: Decimal | str,
        data_base: date | None = None,
        data_pagamento: date | None = None,
        data_informacao: date | None = None,
        periodo_referencia: str = "",
        isento_ir: bool = False,
        ano_referencia: int | None = None,
        nota_isencao: str | None = None,
        codigo_isin: str | None = None,
        codigo_negociacao: str | None = None,
        entidade_nome: str | None = None,
        entidade_cnpj: str | None = None,
        entidade_nome_administrador: str | None = None,
        entidade_cnpj_administrador: str | None = None,
        entidade_responsavel: str | None = None,
        entidade_telefone: str | None = None,
        fonte: str = "B3",
        prioridade: int | None = None,
        documento_relativo: str | None = None,
        documento_id: str | None = None,
        url: str | None = None,
        observado_em: str | None = None,
        fonte_instrumento: str | None = None,
    ) -> str:
        """Grava/deduplica um provento com evidência e prioridade."""
        ...

    def obter_proventos(
        self: MarketProventosPort, ticker: str
    ) -> list[ProventoRegistro]:
        """Retorna proventos estruturados do ticker com evidências."""
        ...

    def obter_dividendos(
        self: MarketProventosPort, ticker: str, reference_date: date
    ) -> list[DividendoConsolidado]:
        """Retorna dividendos consolidados reconstruídos do banco."""
        ...


__all__ = [
    "VALOR_FONTE_LEGADO",
    "VALOR_FONTE_SQLITE",
    "MarketIdentityPort",
    "MarketIndexPort",
    "MarketProventosPort",
    "MarketQuotesPort",
    "MarketShortInterestPort",
    "MarketSourceGate",
]
