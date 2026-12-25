"""Métodos SQLite de séries de índice e carteiras do repositório B3."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime

from flowscope.application.market_ports import MarketIndexPort
from flowscope.domain.index_history import IndexClose
from flowscope.infrastructure.b3.parser import INDEX_HISTORY_SCHEMA_VERSION

logger = logging.getLogger("flowscope")


class B3RepositorySqliteIndexMixin:
    """Leitura/revalidação SQLite de séries de índice e carteiras."""

    _indexes: MarketIndexPort | None
    _client: object

    def _get_index_year_sqlite(
        self: B3RepositorySqliteIndexMixin, index: str, year: int
    ) -> list[IndexClose]:
        """Lê a série do banco e mantém apenas metadado de frescor no cache."""
        inicio = date(year, 1, 1)
        fim = date(year, 12, 31)
        persistidos = self._indexes.obter_fechamentos(index, inicio, fim)
        chave = f"index_history_{index}_{year}"
        cache = getattr(self._client, "_cache", None)
        meta = cache.read_meta(chave) if hasattr(cache, "read_meta") else None
        fresco = meta is not None and _serie_sqlite_fresca(meta, year)
        if _usar_serie_persistida(fresco, persistidos, meta, year):
            return persistidos
        fechamentos = self._buscar_fechamentos_ano(index, year)
        if not fechamentos and persistidos:
            logger.warning(
                "Performance: usando fechamentos persistidos de %s/%s após "
                "falha na atualização",
                index,
                year,
            )
            return persistidos
        if fechamentos:
            self._indexes.salvar_fechamentos(
                index, fechamentos, ano_atual=date.today().year
            )
        self._gravar_frescor_indice(cache, chave, index, year)
        return self._indexes.obter_fechamentos(index, inicio, fim)

    def _buscar_fechamentos_ano(
        self: B3RepositorySqliteIndexMixin, index: str, year: int
    ) -> list[IndexClose]:
        """Busca a série do ano isolando falhas de rede do cliente."""
        try:
            return list(
                self._client.fetch_index_daily_history(index, year)
            )
        except Exception:
            logger.warning(
                "Falha ao buscar série do índice %s/%s",
                index,
                year,
                exc_info=True,
            )
            return []

    def _gravar_frescor_indice(
        self: B3RepositorySqliteIndexMixin, cache: object, chave: str, index: str, year: int
    ) -> None:
        """Grava somente metadados de frescor/versão da série."""
        if not hasattr(cache, "write_meta"):
            return
        cache.write_meta(
            chave,
            {
                "cached_at": datetime.now(UTC).isoformat(),
                "schema_version": INDEX_HISTORY_SCHEMA_VERSION,
                "index": index,
                "year": year,
            },
        )

    def _index_tickers_sqlite(
        self: B3RepositorySqliteIndexMixin,
        index: str,
        progress_callback: Callable[[str, bool], None] | None,
    ) -> list[str]:
        """Serve a carteira persistida e revalida quando o frescor expira."""
        corrente = self._indexes.obter_carteira_corrente(index)
        cache = getattr(self._client, "_cache", None)
        meta = (
            cache.read_meta(f"portfolio_{index}")
            if hasattr(cache, "read_meta")
            else None
        )
        if corrente and (meta is None or _portfolio_fresco(meta)):
            return corrente
        tickers = self._client.fetch_portfolio(
            index, progress_callback=progress_callback
        )
        if not tickers:
            return corrente
        if not corrente or tickers != corrente:
            self._indexes.salvar_snapshot_carteira(
                index,
                tickers,
                observado_em=datetime.now(UTC).isoformat(),
                fonte="B3",
            )
        if hasattr(cache, "write_meta"):
            cache.write_meta(
                f"portfolio_{index}",
                {
                    "cached_at": datetime.now(UTC).isoformat(),
                    "index": index,
                },
            )
        return tickers


def _usar_serie_persistida(
    fresco: bool,
    persistidos: list[IndexClose],
    meta: object,
    year: int,
) -> bool:
    """Indica se os fechamentos persistidos já satisfazem a leitura."""
    if persistidos and meta is None:
        return True
    return fresco and (bool(persistidos) or year < date.today().year)


def _serie_sqlite_fresca(
    meta: object, year: int
) -> bool:
    """Verifica versão/TTL do metadado de frescor da série anual."""
    if not isinstance(meta, dict):
        return False
    if meta.get("schema_version") != INDEX_HISTORY_SCHEMA_VERSION:
        return False
    bruto = meta.get("cached_at")
    if not isinstance(bruto, str):
        return False
    try:
        momento = datetime.fromisoformat(bruto)
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    ttl = 1 if year >= date.today().year else 36500
    return (datetime.now(UTC) - momento).days < ttl


def _portfolio_fresco(meta: object) -> bool:
    """Verifica TTL de 7 dias do metadado de frescor da carteira."""
    if not isinstance(meta, dict) or not isinstance(meta.get("cached_at"), str):
        return False
    try:
        momento = datetime.fromisoformat(str(meta["cached_at"]))
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return (datetime.now(UTC) - momento).days < 7


