"""Auxiliares das ações do mapa mental (execução síncrona e clipboard)."""

from __future__ import annotations

import logging

from flowscope.presentation.gui.background.events import Outcome

logger = logging.getLogger("flowscope")


class ContextoNulo:
    """Contexto mínimo para execução síncrona sem BackgroundManager."""

    token = None

    def progress(
        self: ContextoNulo,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        """Ignora progresso em execução síncrona."""


class EventoNulo:
    """Evento de término sintético para execução síncrona."""

    outcome = Outcome.SUCESSO


def copiar_mapa(texto: str, host: object) -> None:
    """Copia o texto do mapa usando pyxclip ou fallback do host/Tk."""
    if not texto:
        return
    try:
        import pyxclip

        pyxclip.copy(texto)
    except (OSError, ImportError):
        _fallback(texto, host)
    flash = getattr(host, "_flash_status", None)
    if callable(flash):
        flash("Mapa mental copiado!", "✓")


def _fallback(texto: str, host: object) -> None:
    """Aplica o fallback de clipboard do host ou do Tk."""
    fallback = getattr(host, "_fallback_clipboard_text", None)
    if callable(fallback):
        fallback(texto)
        return
    try:
        host.clipboard_clear()
        host.clipboard_append(texto)
        host.update_idletasks()
    except Exception:
        logger.warning("Falha ao copiar mapa mental", exc_info=True)
