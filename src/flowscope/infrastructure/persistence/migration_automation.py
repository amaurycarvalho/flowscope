"""Ligação de infraestrutura do orquestrador de migração automática."""

from __future__ import annotations

import logging
from pathlib import Path

from flowscope.application.migracao_automatica import (
    OrquestradorMigracaoAutomatica,
)
from flowscope.infrastructure.action_lock import (
    ActionLock,
    caminho_lock_global,
)


def construir_orquestrador_migracao(
    dominios: dict[str, object],
    *,
    cache_dir: Path | None = None,
    logger: logging.Logger | None = None,
    espera_lock: float = 0.0,
) -> OrquestradorMigracaoAutomatica:
    """Monta o orquestrador com o lock global de ação."""
    return OrquestradorMigracaoAutomatica(
        dominios,
        lock=ActionLock(caminho=caminho_lock_global(cache_dir)),
        espera_lock=espera_lock,
        logger=logger,
    )


__all__ = ["construir_orquestrador_migracao"]
