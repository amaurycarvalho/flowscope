"""Fachada única dos repositórios SQLite do domínio de mercado."""

from __future__ import annotations

from datetime import date

from flowscope.domain.market import DOMINIO_MERCADO  # noqa: F401
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import DecimalCodec
from flowscope.infrastructure.persistence.market_decimals import market_codec
from flowscope.infrastructure.persistence.market_identity_repository import (
    MarketIdentityRepository,
)
from flowscope.infrastructure.persistence.market_index_repository import (
    MarketIndexRepository,
)
from flowscope.infrastructure.persistence.market_provento_repository import (
    MarketProventoRepository,
)
from flowscope.infrastructure.persistence.market_quotes_repository import (
    MarketQuotesRepository,
)
from flowscope.infrastructure.persistence.market_short_interest_repository import (
    MarketShortInterestRepository,
)


class MarketRepository(
    MarketIdentityRepository,
    MarketQuotesRepository,
    MarketIndexRepository,
    MarketShortInterestRepository,
    MarketProventoRepository,
):
    """Fachada única dos repositórios de mercado sobre o mesmo gerenciador."""

    def __init__(
        self: MarketRepository, manager: DatabaseManager, codec: DecimalCodec | None = None
    ) -> None:
        """Inicializa todos os repositórios com codec compartilhado."""
        codec = codec or market_codec()
        MarketIdentityRepository.__init__(self, manager)
        MarketQuotesRepository.__init__(self, manager, codec)
        MarketIndexRepository.__init__(self, manager, codec)
        MarketShortInterestRepository.__init__(self, manager, codec)
        MarketProventoRepository.__init__(self, manager, codec)

    def datas_referencia_disponiveis(self: MarketRepository) -> list[date]:
        """Retorna datas com saldos de short interest persistidos."""
        return MarketShortInterestRepository.datas_referencia_disponiveis(self)


__all__ = [
    "MarketIdentityRepository",
    "MarketIndexRepository",
    "MarketProventoRepository",
    "MarketQuotesRepository",
    "MarketRepository",
    "MarketShortInterestRepository",
]
