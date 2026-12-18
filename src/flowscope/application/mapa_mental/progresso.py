"""Progresso numérico compatível com callbacks legados do mapa mental."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TypeAlias

ProgressoCallback: TypeAlias = Callable[..., None]


def _aceita_numerico(progress: ProgressoCallback) -> bool:
    """Indica se o callback aceita detalhe, atual e total."""
    try:
        assinatura = inspect.signature(progress)
    except (TypeError, ValueError):
        return False
    parametros = assinatura.parameters.values()
    if any(
        item.kind is inspect.Parameter.VAR_POSITIONAL for item in parametros
    ):
        return True
    posicionais = [
        item
        for item in parametros
        if item.kind
        in (item.POSITIONAL_ONLY, item.POSITIONAL_OR_KEYWORD)
    ]
    return len(posicionais) >= 3


def notificar(
    progress: ProgressoCallback | None,
    detalhe: str,
    atual: int,
    total: int,
) -> None:
    """Publica progresso preservando callbacks que só recebem o detalhe."""
    if progress is None:
        return
    if _aceita_numerico(progress):
        progress(detalhe, atual, total)
    else:
        progress(detalhe)


def escalonar(atual: int, total: int, inicio: int, fim: int) -> int:
    """Retorna a fração ``atual/total`` mapeada para ``inicio..fim``."""
    if total <= 0:
        return fim
    fracao = max(0.0, min(atual / total, 1.0))
    return round(inicio + (fim - inicio) * fracao)
