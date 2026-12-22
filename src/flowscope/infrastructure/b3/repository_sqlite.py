"""Métodos SQLite e de aquisição do repositório de dados de mercado."""

from __future__ import annotations

from flowscope.application.market_ports import MarketSourceGate
from flowscope.domain.market import DOMINIO_MERCADO
from flowscope.infrastructure.b3.repository_sqlite_index import (
    B3RepositorySqliteIndexMixin,
)
from flowscope.infrastructure.b3.repository_sqlite_trades import (
    B3RepositorySqliteTradesMixin,
)


class B3RepositorySqliteMixin(
    B3RepositorySqliteIndexMixin, B3RepositorySqliteTradesMixin
):
    """Combina leitura SQLite de índices e aquisição de cotações."""

    _gate: MarketSourceGate | None

    def _sqlite_ativo(self: B3RepositorySqliteMixin) -> bool:
        """Indica se o domínio de mercado está em SQLite."""
        return (
            self._gate is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )
