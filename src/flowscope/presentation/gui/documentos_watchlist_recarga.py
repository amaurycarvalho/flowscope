"""Recarga dos painéis afetados ao término do lote "Atualizar tudo"."""

from __future__ import annotations

from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
)


class DocumentosWatchlistRecargaMixin:
    """Recarrega Documentos, Notícias e Mapa Mental conforme as etapas."""

    def _recarregar_painel_apos_lote_watchlist(
        self: DocumentosWatchlistRecargaMixin,
        resultado: ResultadoLoteDocumentos | None = None,
    ) -> None:
        """Recarrega os painéis afetados e reevalua o resumo de documentos."""
        self._recarregar_documentos_apos_lote()
        if resultado is None or self._mapas_executados(resultado):
            self._recarregar_mapa_apos_lote()
        if resultado is not None and self._noticias_executadas(resultado):
            self._recarregar_noticias_apos_lote()

    def _recarregar_documentos_apos_lote(
        self: DocumentosWatchlistRecargaMixin,
    ) -> None:
        """Relê o catálogo do ticker apresentado e reevalua o resumo."""
        painel = getattr(self, "_documents_panel", None)
        if painel is None:
            return
        obter_ticker = getattr(self, "_ticker_apresentado", None)
        ticker = obter_ticker() if callable(obter_ticker) else None
        submeter = getattr(self, "_submeter_leitura_documentos", None)
        if callable(submeter):
            submeter(ticker)
        refresh = getattr(painel, "refresh_resumir_button", None)
        if callable(refresh):
            refresh()

    def _recarregar_mapa_apos_lote(
        self: DocumentosWatchlistRecargaMixin,
    ) -> None:
        """Relê o painel de Mapa Mental quando a etapa de mapas rodou."""
        painel_mapa = getattr(self, "_mapa_mental_panel", None)
        if painel_mapa is not None:
            painel_mapa.recarregar()

    def _recarregar_noticias_apos_lote(
        self: DocumentosWatchlistRecargaMixin,
    ) -> None:
        """Remonta a árvore de Notícias quando notícias ou resumos rodaram."""
        remontar = getattr(self, "_remontar_noticias", None)
        if callable(remontar):
            remontar()
            return
        submeter = getattr(self, "_submeter_leitura_noticias", None)
        if callable(submeter):
            obter_data = getattr(self, "_data_referencia", None)
            data = obter_data() if callable(obter_data) else None
            submeter(data)

    @staticmethod
    def _mapas_executados(resultado: ResultadoLoteDocumentos) -> bool:
        """Indica se a etapa de mapas mentais foi executada no lote."""
        return bool(
            resultado.mapas
            or resultado.mapa_cota_esgotada
            or resultado.mapa_cancelado
        )

    @staticmethod
    def _noticias_executadas(resultado: ResultadoLoteDocumentos) -> bool:
        """Indica se aquisição ou resumo de notícias rodou no lote."""
        return (
            resultado.noticias is not None
            or resultado.resumo_noticias is not None
        )
