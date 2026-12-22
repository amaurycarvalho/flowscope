"""Repositório de dados da B3 que combina o cliente HTTP e o cache local."""

import logging
from collections.abc import Callable, Iterable
from datetime import date
from decimal import Decimal, InvalidOperation

from flowscope.application.calendar.ports import (
    BusinessDayLookup,
    WeekendBusinessDayLookup,
)
from flowscope.application.cancellation import CancellationToken
from flowscope.application.market_ports import (
    MarketIndexPort,
    MarketQuotesPort,
    MarketSourceGate,
)
from flowscope.application.ports import DataRepository, IndexHistoryRepository
from flowscope.domain.entities import TradeDay
from flowscope.domain.index_history import IndexClose
from flowscope.domain.market import DOMINIO_MERCADO
from flowscope.domain.sampling import SamplingConfig
from flowscope.infrastructure.b3.calendar import fibonacci_dates, resolve_dates
from flowscope.infrastructure.b3.client import B3Client
from flowscope.infrastructure.b3.parser import (
    INDEX_HISTORY_SCHEMA_VERSION,
)
from flowscope.infrastructure.b3.repository_sqlite import B3RepositorySqliteMixin

logger = logging.getLogger(__name__)

#: TTL efetivamente imutável para anos anteriores ao corrente.
_IMMUTABLE_TTL_DAYS = 36500


def _checar(cancel_token: CancellationToken | None) -> None:
    """Lança ``OperacaoCancelada`` quando o cancelamento foi solicitado."""
    if cancel_token is not None:
        cancel_token.raise_if_cancelled()


class B3DataRepository(B3RepositorySqliteMixin, DataRepository, IndexHistoryRepository):
    """Implementa os ports de dados e de série de índices com cache local."""

    def __init__(
        self: "B3DataRepository",
        client: B3Client | None = None,
        business_day: BusinessDayLookup | None = None,
        *,
        quotes_port: MarketQuotesPort | None = None,
        index_port: MarketIndexPort | None = None,
        gate: MarketSourceGate | None = None,
    ) -> None:
        """Inicializa o repositório com o cliente B3, lookup e portas."""
        self._business_day = business_day or WeekendBusinessDayLookup()
        self._client = client or B3Client(business_day=self._business_day)
        self._quotes = quotes_port
        self._indexes = index_port
        self._gate = gate

    def get_available_dates(self: "B3DataRepository", ref_date: date,
                            config: SamplingConfig | None = None) -> list[date]:
        """Calcula as datas de amostragem disponíveis a partir da data de referência e da configuração."""
        _SAMPLING_METHODS = frozenset({
            "fibonacci", "fibonacci_reverse", "fibonacci_double",
            "monte_carlo", "monte_carlo_double",
        })

        if config is None:
            return fibonacci_dates(ref_date, business_day=self._business_day)

        has_data = self._has_data if config.method in _SAMPLING_METHODS else None

        if config.period_days == 30 and config.method == "fibonacci":
            return fibonacci_dates(
                ref_date,
                has_data=has_data,
                business_day=self._business_day,
            )

        return resolve_dates(
            ref_date,
            config,
            has_data=has_data,
            business_day=self._business_day,
        )

    def _sqlite_ativo(self: "B3DataRepository") -> bool:
        """Indica se o domínio de mercado está em SQLite."""
        return (
            self._gate is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )

    def _has_data(self: "B3DataRepository", d: date) -> bool:
        if self._sqlite_ativo() and self._quotes is not None:
            return self._quotes.possui_dados(d)
        content = self._client._cache.get(d)
        if content is None:
            return True
        lines = content.splitlines()
        if not lines:
            return False
        data_start = 1 if not lines[0].startswith("RptDt") else 0
        return len(lines) > data_start + 1

    def get_index_history(
        self: "B3DataRepository", index: str, start: date, end: date
    ) -> list[IndexClose]:
        """Retorna a série de fechamentos do índice no intervalo inclusivo."""
        if end < start:
            return []
        fechamentos: list[IndexClose] = []
        for year in range(start.year, end.year + 1):
            if self._sqlite_ativo() and self._indexes is not None:
                fechamentos.extend(self._get_index_year_sqlite(index, year))
            else:
                fechamentos.extend(self._get_index_year(index, year))
        return [c for c in fechamentos if start <= c.date <= end]

    def _get_index_year(
        self: "B3DataRepository", index: str, year: int
    ) -> list[IndexClose]:
        """Obtém a série de um ano, usando o cache por ``(índice, ano)``."""
        key = f"index_history_{index}_{year}"
        ttl = 1 if year >= date.today().year else _IMMUTABLE_TTL_DAYS

        def _fetch() -> dict[str, object]:
            fechamentos = self._client.fetch_index_daily_history(index, year)
            return {
                "schema_version": INDEX_HISTORY_SCHEMA_VERSION,
                "index": index,
                "year": year,
                "values": [
                    [c.date.isoformat(), str(c.close)] for c in fechamentos
                ],
            }

        cache = self._client._cache
        data = cache.get_or_fetch(key, ttl_days=ttl, fetch_fn=_fetch)
        if data.get("schema_version") != INDEX_HISTORY_SCHEMA_VERSION:
            logger.info(
                "Invalidando cache da série %s/%s por mudança de schema",
                index,
                year,
            )
            cache.invalidate(key)
            data = cache.get_or_fetch(key, ttl_days=ttl, fetch_fn=_fetch)
        fechamentos = _closes_from_values(data.get("values"))
        if not fechamentos:
            logger.warning(
                "Performance: série vazia para o índice %s no ano %s",
                index,
                year,
            )
        return fechamentos

    def get_index_tickers(self: "B3DataRepository", index: str,
                          progress_callback: Callable[[str, bool], None] | None = None,
                          cancel_token: CancellationToken | None = None) -> list[str]:
        """Retorna a lista de tickers do índice, informando o progresso via callback."""
        _checar(cancel_token)
        if self._sqlite_ativo() and self._indexes is not None:
            return self._index_tickers_sqlite(index, progress_callback)
        return self._client.fetch_portfolio(index, progress_callback=progress_callback)

    def fetch_trades(
        self: "B3DataRepository", date_range: Iterable[date], tickers: list[str] | None = None,
        progress_callback: Callable[[str, bool], None] | None = None,
        cache_only: bool = False,
        cancel_token: CancellationToken | None = None,
    ) -> list[TradeDay]:
        """Baixa e combina as negociações das datas informadas, filtrando por tickers quando indicado."""
        if self._sqlite_ativo() and self._quotes is not None:
            return self._fetch_trades_sqlite(
                date_range,
                tickers,
                progress_callback,
                cache_only,
                cancel_token,
            )
        return self._fetch_trades_legado(
            date_range, tickers, progress_callback, cache_only, cancel_token
        )


def _closes_from_values(values: object) -> list[IndexClose]:
    """Reconstrói a série a partir do payload em cache, tolerando entradas inválidas."""
    if not isinstance(values, list):
        return []
    fechamentos: list[IndexClose] = []
    for item in values:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        try:
            momento = date.fromisoformat(str(item[0]))
            fechamento = IndexClose(date=momento, close=Decimal(str(item[1])))
        except (TypeError, ValueError, InvalidOperation):
            continue
        fechamentos.append(fechamento)
    return fechamentos
