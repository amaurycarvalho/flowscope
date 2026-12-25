"""Adaptador gateado da porta de histórico fundamentalista.

Seleciona o store legado antes do cutover e somente o repositório SQLite
depois dele, sem dual-write e sem ler o JSON legado quando a fonte ativa é
SQLite.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from flowscope.application.fundamental_ports import (
    FundamentalHistoryStore,
    ObservacaoArmazenada,
)
from flowscope.application.market_ports import MarketSourceGate
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.persistence import DOMINIO_FUNDAMENTOS


class GatedFundamentalHistoryStore:
    """Cumpre ``FundamentalHistoryStore`` selecionando a fonte ativa."""

    def __init__(
        self: GatedFundamentalHistoryStore,
        *,
        gate: MarketSourceGate,
        legacy: FundamentalHistoryStore,
        sqlite: FundamentalHistoryStore,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o repositório SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def obter(
        self: GatedFundamentalHistoryStore, ticker: str, data: date
    ) -> AnaliseFundamental | None:
        """Consulta a observação exata na fonte ativa."""
        return self._ativo().obter(ticker, data)

    def obter_com_metadados(
        self: GatedFundamentalHistoryStore, ticker: str, data: date
    ) -> ObservacaoArmazenada | None:
        """Consulta a observação com metadados na fonte ativa."""
        return self._ativo().obter_com_metadados(ticker, data)

    def datas_com_cache_valido(
        self: GatedFundamentalHistoryStore, tickers: Sequence[str]
    ) -> list[date]:
        """Lista datas com cache válido na fonte ativa."""
        return self._ativo().datas_com_cache_valido(tickers)

    def historico(
        self: GatedFundamentalHistoryStore,
        ticker: str,
        inicio: date,
        fim: date,
    ) -> list:
        """Consulta o histórico na fonte ativa."""
        return self._ativo().historico(ticker, inicio, fim)

    def datas(
        self: GatedFundamentalHistoryStore, ticker: str
    ) -> list[date]:
        """Lista as datas retidas na fonte ativa."""
        return self._ativo().datas(ticker)

    def obter_em_ou_antes(
        self: GatedFundamentalHistoryStore, ticker: str, data: date
    ) -> AnaliseFundamental | None:
        """Consulta a observação mais recente até a data na fonte ativa."""
        return self._ativo().obter_em_ou_antes(ticker, data)

    def registrar(
        self: GatedFundamentalHistoryStore,
        ticker: str,
        data: date,
        analise: AnaliseFundamental,
        *,
        force: bool = False,
    ) -> None:
        """Registra a observação somente na fonte ativa."""
        self._ativo().registrar(ticker, data, analise, force=force)

    def _ativo(self: GatedFundamentalHistoryStore) -> FundamentalHistoryStore:
        """Retorna o store correspondente à fonte ativa do domínio."""
        if self._gate.active_source(DOMINIO_FUNDAMENTOS) == "sqlite":
            return self._sqlite
        return self._legacy


__all__ = ["GatedFundamentalHistoryStore"]
