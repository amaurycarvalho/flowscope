"""Métodos SQLite e legados de cotações diárias do repositório B3."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime

from flowscope.application.cancellation import CancellationToken
from flowscope.application.market_ports import MarketQuotesPort
from flowscope.domain.entities import TradeDay
from flowscope.infrastructure.b3.parser import ParseError, parse_csv

logger = logging.getLogger(__name__)


def _checar(cancel_token: CancellationToken | None) -> None:
    """Lança ``OperacaoCancelada`` quando o cancelamento foi solicitado."""
    if cancel_token is not None:
        cancel_token.raise_if_cancelled()


class B3RepositorySqliteTradesMixin:
    """Aquisição/leitura SQLite e legada de cotações diárias."""

    _quotes: MarketQuotesPort | None
    _client: object

    def _fetch_trades_sqlite(
        self: B3RepositorySqliteTradesMixin,
        date_range: Iterable[date],
        tickers: list[str] | None,
        progress_callback: Callable[[str, bool], None] | None,
        cache_only: bool,
        cancel_token: CancellationToken | None,
    ) -> list[TradeDay]:
        """Pós-cutover: lê cotações do banco e persiste novas aquisições."""
        all_trades: list[TradeDay] = []
        for d in date_range:
            _checar(cancel_token)
            persistidas = self._quotes.obter_cotacoes(d, d, tickers)
            if persistidas:
                all_trades.extend(persistidas)
                continue
            if cache_only:
                continue
            try:
                conteudo = self._client.fetch_file(
                    d,
                    progress_callback=progress_callback,
                    cache_only=False,
                )
                if conteudo is None:
                    continue
                self._persistir_csv(d, conteudo)
                all_trades.extend(self._quotes.obter_cotacoes(d, d, tickers))
            except ParseError as e:
                logger.warning("Erro ao processar CSV da data %s: %s", d, e)
                if progress_callback:
                    progress_callback(f"{d} (erro ao processar CSV)", True)
            except Exception as e:
                logger.warning(
                    "Erro ao baixar dados da data %s: %s. Pulando esta data.", d, e
                )
                if progress_callback:
                    progress_callback(f"{d} (erro ao baixar)", True)
        return all_trades

    def _persistir_csv(self: B3RepositorySqliteTradesMixin, d: date, conteudo: str) -> None:
        """Grava proveniência e cotações normalizadas do CSV adquirido."""
        trades = parse_csv(conteudo)
        momento = datetime.now(UTC).isoformat()
        arquivo = self._quotes.salvar_arquivo(
            data_pregao=d,
            caminho_relativo=f"{d.isoformat()}.csv",
            hash_sha256=hashlib.sha256(conteudo.encode("utf-8")).hexdigest(),
            processado_em=momento,
        )
        for trade in trades:
            self._quotes.salvar_cotacao(
                trade,
                arquivo_id=arquivo.id,
                fonte="B3",
                observado_em=momento,
            )


    def _fetch_trades_legado(
        self: B3RepositorySqliteTradesMixin,
        date_range: Iterable[date],
        tickers: list[str] | None,
        progress_callback: Callable[[str, bool], None] | None,
        cache_only: bool,
        cancel_token: CancellationToken | None,
    ) -> list[TradeDay]:
        """Baixa e combina negociações pelo cache/CSV legado."""
        all_trades: list[TradeDay] = []
        for d in date_range:
            _checar(cancel_token)
            try:
                content = self._client.fetch_file(
                    d, progress_callback=progress_callback, cache_only=cache_only,
                )
                if content is None:
                    continue
                trades = parse_csv(content)
                if tickers is not None:
                    trades = [t for t in trades if t.ticker.value in tickers]
                all_trades.extend(trades)
            except ParseError as e:
                logger.warning("Erro ao processar CSV da data %s: %s", d, e)
                if progress_callback:
                    progress_callback(f"{d} (erro ao processar CSV)", True)
                continue
            except Exception as e:
                logger.warning(
                    "Erro ao baixar dados da data %s: %s. Pulando esta data.", d, e
                )
                if progress_callback:
                    progress_callback(f"{d} (erro ao baixar)", True)
                continue
        return all_trades

