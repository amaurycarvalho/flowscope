"""Aquisição de carteiras de índice do cliente B3 (legado e SQLite)."""

from __future__ import annotations

import base64
import logging
from collections.abc import Callable
from datetime import UTC, datetime

from flowscope.application.market_ports import (
    MarketIndexPort,
    MarketSourceGate,
)
from flowscope.domain.market import DOMINIO_MERCADO, CarteiraItem
from flowscope.infrastructure.b3.parser import (
    parse_index_csv,
    parse_index_csv_itens,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.http_retry import executar_com_retry

logger = logging.getLogger(__name__)


def _freshness_valida(
    meta: dict[str, object] | None, *, ttl_days: int
) -> bool:
    """Indica se o metadado de frescor está dentro do TTL informado."""
    if not isinstance(meta, dict):
        return False
    bruto = meta.get("cached_at")
    if not isinstance(bruto, str) or not bruto:
        return False
    try:
        momento = datetime.fromisoformat(bruto)
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return (datetime.now(UTC) - momento).days < ttl_days


def _snapshot_fresco(port: MarketIndexPort, index: str) -> bool:
    """Verifica o TTL de 7 dias do snapshot persistido da carteira."""
    snapshot = port.obter_snapshot_carteira(index)
    if snapshot is None:
        return False
    try:
        momento = datetime.fromisoformat(snapshot.observado_em)
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return (datetime.now(UTC) - momento).days < 7


def _notificar_portfolio(
    index: str,
    tickers: list[str],
    progress_callback: Callable[[str, bool], None] | None,
) -> None:
    """Retorna o callback padrão de progresso da carteira."""
    if progress_callback:
        progress_callback(f"Portfólio {index}: {len(tickers)} ativos", False)


class B3ClientPortfolioMixin:
    """Métodos de leitura/aquisição de carteiras do cliente B3."""

    _cache: CacheManager
    _index_port: MarketIndexPort | None
    _gate: MarketSourceGate | None

    def _build_portfolio_url(
        self: B3ClientPortfolioMixin, index: str, language: str = "pt-br"
    ) -> str:
        """Monta a URL da carteira (sobrescrita pelo cliente concreto)."""
        raise NotImplementedError


    def _sqlite_ativo(self: B3ClientPortfolioMixin) -> bool:
        """Indica se o gate e a porta de índices estão ativos em SQLite."""
        return (
            self._gate is not None
            and self._index_port is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )

    def _fetch_portfolio_legado(
        self: B3ClientPortfolioMixin,
        index: str,
        language: str,
        progress_callback: Callable[[str, bool], None] | None,
    ) -> list[str]:
        """Comportamento legado: cache JSON com payload e TTL de 7 dias."""
        def _fetch() -> dict[str, object]:
            tickers = self._baixar_portfolio(index, language, persistir=False)
            return {"tickers": tickers, "index": index}

        try:
            key = f"portfolio_{index}"
            data = self._cache.get_or_fetch(key, ttl_days=7, fetch_fn=_fetch)
            result = data["tickers"]
            if not result:
                self._cache.invalidate(key)
                raise RuntimeError(f"Cached empty result for {index}")
            if progress_callback:
                progress_callback(f"Portfólio {index}: {len(result)} ativos", False)
            return result
        except Exception:
            logger.exception("Failed to fetch portfolio %s", index)
            if progress_callback:
                progress_callback(f"Falha ao baixar portfólio {index}", True)
            return []

    def _fetch_portfolio_sqlite(
        self: B3ClientPortfolioMixin,
        index: str,
        language: str,
        progress_callback: Callable[[str, bool], None] | None,
    ) -> list[str]:
        """Pós-cutover: lê snapshot do banco e mantém só frescor no cache."""
        key = f"portfolio_{index}"
        try:
            persistido = self._index_port.obter_carteira_corrente(index)
            meta = self._cache.read_meta(key)
            if persistido and (
                _freshness_valida(meta, ttl_days=7)
                or (meta is None and _snapshot_fresco(self._index_port, index))
            ):
                _notificar_portfolio(index, persistido, progress_callback)
                return persistido
            itens = self._baixar_portfolio(index, language, persistir=True)
            result = [item.ticker for item in itens]
            _notificar_portfolio(index, result, progress_callback)
            return result
        except Exception:
            logger.exception("Failed to fetch portfolio %s", index)
            if progress_callback:
                progress_callback(f"Falha ao baixar portfólio {index}", True)
            return []

    def _baixar_portfolio(
        self: B3ClientPortfolioMixin, index: str, language: str, *, persistir: bool
    ) -> list[str] | list[CarteiraItem]:
        """Baixa, decodifica e (quando pós-cutover) persiste a carteira."""
        import requests

        url = self._build_portfolio_url(index, language)
        logger.info("Fetching portfolio %s via %s", index, url)

        def _fazer() -> requests.Response:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            return resp

        resp = executar_com_retry(_fazer, metodo="GET")
        raw = resp.text.strip()
        logger.info("Response for %s: %d bytes", index, len(raw))
        if not raw:
            raise RuntimeError(f"Empty response for portfolio {index}")
        try:
            decoded = base64.b64decode(raw).decode("latin-1")
        except (ValueError, TypeError):
            decoded = raw
        if not persistir:
            tickers = parse_index_csv(decoded)
            logger.info("Parsed %d tickers from %s", len(tickers), index)
            if not tickers:
                raise RuntimeError(f"No tickers parsed for {index}")
            return tickers
        itens = parse_index_csv_itens(decoded)
        if not itens:
            raise RuntimeError(f"No tickers parsed for {index}")
        agora = datetime.now(UTC).isoformat()
        snapshot_id, _ = self._index_port.salvar_snapshot_carteira(
            index,
            itens,
            observado_em=agora,
            fonte="B3",
        )
        del snapshot_id
        self._cache.write_meta(
            f"portfolio_{index}",
            {"cached_at": agora, "index": index},
        )
        logger.info("Parsed %d tickers from %s", len(itens), index)
        return itens
