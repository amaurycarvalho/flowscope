"""Ação de atualização em lote dos documentos da watchlist na GUI."""

from __future__ import annotations

from flowscope.presentation.documentos_lote import (
    PainelDocumentosHeadless,
    PendenciasDocumentos,
    detectar_pendencias_documentos,
)
from flowscope.presentation.gui.background.events import Outcome
from flowscope.presentation.gui.documentos_watchlist_job import (
    GRUPO,
    POLITICA,
    RecursosResumoWatchlist,
    executar_atualizacao_watchlist,
    lote_ativo,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    mensagem_lote_documentos,
)


class DocumentosWatchlistActionsMixin:
    """Submete o lote da watchlist e aplica progresso e desfecho na GUI."""

    def _recursos_resumo_watchlist(
        self: DocumentosWatchlistActionsMixin,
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

        mapa_adaptadores = getattr(self, "_mapa_mental_adapters", None)
        if mapa_adaptadores is None:
            montar_mapa = getattr(self, "_adaptadores_mapa_mental", None)
            if callable(montar_mapa):
                try:
                    mapa_adaptadores = montar_mapa()
                except Exception:
                    mapa_adaptadores = None
        atualizar_mapa = getattr(mapa_adaptadores, "atualizar", None)
        return RecursosResumoWatchlist(
            disponivel=disponivel,
            detectar_pendencias=detectar,
            painel=PainelDocumentosHeadless(
                summary, text_store, guidance
            ),
            inferencia=inferencia,
            mapa=atualizar_mapa,
        )

    def _on_atualizar_todos_documentos(
        self: DocumentosWatchlistActionsMixin,
    ) -> None:
        """Submete a atualização dos documentos de toda a watchlist."""
        lista = getattr(self, "_ticker_list", None)
        tickers = lista.get_tickers() if lista is not None else []
        if not tickers:
            return
        background = getattr(self, "_background", None)
        if background is None or lote_ativo(background):
            return
        aquisicao = getattr(self, "_aquisicao_documentos", None)
        if aquisicao is None:
            return
        reference_date = self._data_referencia()
        aquisicao_titulos = getattr(self, "_aquisicao_titulos", None)
        deduplicar = getattr(self, "_deduplicar_documentos", None)
        resumo = self._recursos_resumo_watchlist()
        alvos = list(tickers)
        estado: dict = {"resultado": ResultadoLoteDocumentos()}

        def trabalho(ctx: object) -> None:
            estado["resultado"] = executar_atualizacao_watchlist(
                ctx,
                alvos,
                reference_date,
                aquisicao_documentos=aquisicao,
                aquisicao_titulos=aquisicao_titulos,
                deduplicar=deduplicar,
                resumo=resumo,
            )

        background.submit(
            trabalho,
            grupo=GRUPO,
            politica=POLITICA,
            cancelavel=True,
            ao_progresso=self._ao_progresso_lote_watchlist,
            ao_termino=lambda evento: self._finalizar_lote_watchlist(
                evento, estado["resultado"]
            ),
        )

    def _ao_progresso_lote_watchlist(
        self: DocumentosWatchlistActionsMixin, evento: object
    ) -> None:
        """Repassa o progresso do lote ao apresentador."""
        atual = getattr(evento, "atual", None)
        total = getattr(evento, "total", None)
        detalhe = getattr(evento, "detalhe", "") or "Atualizando documentos…"
        presenter = getattr(self, "_presenter", None)
        if presenter is not None:
            presenter.on_progress(
                atual if atual is not None else 0,
                total or 1,
                detalhe,
            )

    def _finalizar_lote_watchlist(
        self: DocumentosWatchlistActionsMixin,
        evento: object,
        resultado: ResultadoLoteDocumentos,
    ) -> None:
        """Agenda a recarga do painel e reporta o desfecho agregado."""
        self.after(0, self._recarregar_painel_apos_lote_watchlist)
        if getattr(evento, "outcome", None) is not Outcome.SUCESSO:
            return
        mensagem, icone = mensagem_lote_documentos(resultado)
        self._flash_status(mensagem, icone)

    def _recarregar_painel_apos_lote_watchlist(
        self: DocumentosWatchlistActionsMixin,
    ) -> None:
        """Recarrega o catálogo do ticker apresentado e reevalua o resumo."""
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
        painel_mapa = getattr(self, "_mapa_mental_panel", None)
        if painel_mapa is not None:
            painel_mapa.recarregar()
