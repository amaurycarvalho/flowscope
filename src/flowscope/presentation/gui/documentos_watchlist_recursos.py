"""Fachadas headless de recursos do lote "Atualizar tudo"."""

from __future__ import annotations

import logging

from flowscope.presentation.documentos_lote import (
    PainelDocumentosHeadless,
    PendenciasDocumentos,
    detectar_pendencias_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_job import (
    RecursosResumoWatchlist,
)
from flowscope.presentation.noticias_lote import (
    PainelNoticiasHeadless,
    RecursosNoticiasWatchlist,
)

logger = logging.getLogger("flowscope")


class DocumentosWatchlistRecursosMixin:
    """Monta os recursos de resumo de documentos, notícias e IA do lote."""

    def _recursos_resumo_watchlist(
        self: DocumentosWatchlistRecursosMixin,
    ) -> RecursosResumoWatchlist | None:
        """Monta a fachada headless de resumo a partir dos adaptadores."""
        adaptadores = getattr(self, "_documentos_adapters", None)
        if adaptadores is None:
            return None
        summary = getattr(adaptadores, "summary_service", None)
        text_store = getattr(adaptadores, "text_store", None)
        catalogo = getattr(adaptadores, "catalogo_use_case", None)
        if summary is None or text_store is None or catalogo is None:
            return None
        renda_fixa = getattr(self, "_renda_fixa_adapters", None)
        inferencia = getattr(renda_fixa, "inferencia", None)
        guidance = getattr(adaptadores, "guidance_service", None)
        disponivel = getattr(adaptadores, "llm_available", summary.disponivel)

        def detectar(ticker: str) -> PendenciasDocumentos:
            return detectar_pendencias_documentos(
                catalogo_use_case=catalogo,
                summary_service=summary,
                text_store=text_store,
                guidance_service=guidance,
                inferencia=inferencia,
                ticker=ticker,
            )

        atualizar_mapa = self._atualizar_mapa_watchlist()
        return RecursosResumoWatchlist(
            disponivel=disponivel,
            detectar_pendencias=detectar,
            painel=PainelDocumentosHeadless(summary, text_store, guidance),
            inferencia=inferencia,
            mapa=atualizar_mapa,
        )

    def _atualizar_mapa_watchlist(
        self: DocumentosWatchlistRecursosMixin,
    ) -> object | None:
        """Resolve o caso de uso de atualização de mapas mentais."""
        mapa_adaptadores = getattr(self, "_mapa_mental_adapters", None)
        if mapa_adaptadores is None:
            montar_mapa = getattr(self, "_adaptadores_mapa_mental", None)
            if callable(montar_mapa):
                try:
                    mapa_adaptadores = montar_mapa()
                except Exception:
                    mapa_adaptadores = None
        return getattr(mapa_adaptadores, "atualizar", None)

    def _recursos_noticias_watchlist(
        self: DocumentosWatchlistRecursosMixin,
    ) -> RecursosNoticiasWatchlist | None:
        """Monta a fachada headless de notícias a partir dos adaptadores."""
        adaptadores = getattr(self, "_noticias_adapters", None)
        if adaptadores is None:
            return None
        catalogo = getattr(adaptadores, "catalogo_use_case", None)
        summary = getattr(adaptadores, "summary_service", None)
        text_store = getattr(adaptadores, "text_store", None)
        if catalogo is None or summary is None or text_store is None:
            return None
        baixar_vinculo = getattr(adaptadores, "baixar_vinculo", None)
        painel = PainelNoticiasHeadless(
            catalogo, summary, text_store, baixar_vinculo
        )
        disponivel = getattr(adaptadores, "llm_available", None)
        if not callable(disponivel):
            disponivel = getattr(summary, "disponivel", None)
        return RecursosNoticiasWatchlist(
            disponivel=disponivel,
            painel=painel,
            detectar_pendencias=painel.pendentes_ordenados,
        )

    def _ia_disponivel_watchlist(
        self: DocumentosWatchlistRecursosMixin,
    ) -> bool:
        """Consulta a disponibilidade de IA para habilitar etapas no diálogo."""
        for nome in ("_documentos_adapters", "_noticias_adapters"):
            adaptadores = getattr(self, nome, None)
            if adaptadores is None:
                continue
            consulta = getattr(adaptadores, "llm_available", None)
            if not callable(consulta):
                summary = getattr(adaptadores, "summary_service", None)
                consulta = getattr(summary, "disponivel", None)
            if not callable(consulta):
                continue
            try:
                return bool(consulta())
            except Exception:
                logger.warning(
                    "Falha ao verificar disponibilidade de IA", exc_info=True
                )
                return False
        return False
