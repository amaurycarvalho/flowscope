"""Adaptador gateado da porta de títulos de direitos e obrigações.

Seleciona o cache JSON legado antes do cutover e o snapshot SQLite depois,
sem dual-write quando a fonte ativa é SQLite.
"""

from __future__ import annotations

from pathlib import Path

from flowscope.application.market_ports import MarketSourceGate
from flowscope.application.renda_fixa.portas import TitulosRepository
from flowscope.domain.persistence import DOMINIO_DIREITOS_OBRIGACOES
from flowscope.domain.renda_fixa import CarteiraTitulos


class GatedTitulosRepository:
    """Cumpre ``TitulosRepository`` selecionando a fonte ativa do domínio."""

    def __init__(
        self: GatedTitulosRepository,
        *,
        gate: MarketSourceGate,
        legacy: TitulosRepository,
        sqlite: TitulosRepository,
    ) -> None:
        """Recebe o gate de cutover, o repositório legado e o SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def ler(
        self: GatedTitulosRepository, ticker: str
    ) -> CarteiraTitulos | None:
        """Lê o snapshot corrente na fonte ativa."""
        return self._ativo().ler(ticker)

    def gravar(
        self: GatedTitulosRepository, carteira: CarteiraTitulos
    ) -> None:
        """Grava o snapshot corrente somente na fonte ativa."""
        self._ativo().gravar(carteira)

    def caminho(self: GatedTitulosRepository, ticker: str) -> Path:
        """Mantém o caminho legado para assinatura, sem lê-lo após o cutover."""
        resolver = self._legacy.caminho
        return resolver(ticker)

    def _ativo(self: GatedTitulosRepository) -> TitulosRepository:
        """Retorna o repositório correspondente à fonte ativa do domínio."""
        if (
            self._gate.active_source(DOMINIO_DIREITOS_OBRIGACOES)
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy


__all__ = ["GatedTitulosRepository"]
