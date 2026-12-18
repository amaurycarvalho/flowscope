"""Ação de atualização em lote dos documentos da watchlist na GUI."""

from __future__ import annotations

import logging

from flowscope.presentation.gui.background.events import Outcome
from flowscope.presentation.gui.documentos_watchlist_dialog import (
    AtualizarTudoDialog,
)
from flowscope.presentation.gui.documentos_watchlist_job import (
    GRUPO,
    POLITICA,
    executar_atualizacao_watchlist,
    lote_ativo,
)
from flowscope.presentation.gui.documentos_watchlist_recarga import (
    DocumentosWatchlistRecargaMixin,
)
from flowscope.presentation.gui.documentos_watchlist_recursos import (
    DocumentosWatchlistRecursosMixin,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    mensagem_lote_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    SelecaoAtualizarTudo,
)

logger = logging.getLogger("flowscope")

#: Limite de inatividade aplicado somente ao lote de "Atualizar tudo".
LIMITE_INATIVIDADE_LOTE_S = 600.0


class DocumentosWatchlistActionsMixin(
    DocumentosWatchlistRecursosMixin,
    DocumentosWatchlistRecargaMixin,
):
    """Submete o lote da watchlist e aplica progresso e desfecho na GUI."""

    def _on_atualizar_todos_documentos(
        self: DocumentosWatchlistActionsMixin,
    ) -> None:
        """Abre o diálogo de etapas e submete o lote somente após OK."""
        motivo = self._motivo_bloqueio_atualizar_tudo()
        if motivo:
            self._avisar_status_lote(motivo, "⚠")
            return
        try:
            AtualizarTudoDialog(
                self,
                ia_disponivel=self._ia_disponivel_watchlist,
                on_confirm=self._submeter_lote_watchlist,
            )
        except Exception:
            logger.exception("Falha ao abrir o diálogo de Atualizar tudo")
            self._avisar_status_lote(
                "Não foi possível abrir o diálogo de Atualizar tudo.", "⚠"
            )

    def _motivo_bloqueio_atualizar_tudo(
        self: DocumentosWatchlistActionsMixin,
    ) -> str | None:
        """Retorna o motivo que impede abrir o lote, ou ``None`` se liberado."""
        lista = getattr(self, "_ticker_list", None)
        tickers = lista.get_tickers() if lista is not None else []
        if not tickers:
            return "Watchlist vazia: adicione tickers para usar Atualizar tudo."
        background = getattr(self, "_background", None)
        if background is None or lote_ativo(background):
            return "Já existe uma atualização em lote em andamento."
        if getattr(self, "_aquisicao_documentos", None) is None:
            return "Aquisição de documentos indisponível."
        return None

    def _pode_atualizar_tudo(
        self: DocumentosWatchlistActionsMixin,
    ) -> bool:
        """Indica se o lote pode ser aberto/submetido no estado atual."""
        return self._motivo_bloqueio_atualizar_tudo() is None

    def _avisar_status_lote(
        self: DocumentosWatchlistActionsMixin,
        mensagem: str,
        icone: str = "",
    ) -> None:
        """Exibe o motivo na barra de status, tolerando hosts sem statusbar."""
        for nome in ("_set_status", "_flash_status"):
            notificar = getattr(self, nome, None)
            if callable(notificar):
                notificar(mensagem, icone)
                return

    def _ao_erro_lote_watchlist(
        self: DocumentosWatchlistActionsMixin, evento: object
    ) -> None:
        """Registra e informa a falha inesperada do lote na barra de status."""
        exc = getattr(evento, "excecao", None)
        logger.error(
            "Falha inesperada no lote Atualizar tudo: %s",
            exc,
            exc_info=exc if isinstance(exc, BaseException) else None,
        )
        motivo = f": {exc}" if exc else "."
        self._avisar_status_lote(
            f"Não foi possível concluir Atualizar tudo{motivo}", "⚠"
        )

    def _submeter_lote_watchlist(
        self: DocumentosWatchlistActionsMixin,
        selecao: SelecaoAtualizarTudo,
    ) -> None:
        """Submete o lote com a seleção confirmada e suas dependências."""
        if selecao.vazia:
            self._avisar_status_lote(
                "Selecione ao menos uma etapa para Atualizar tudo.", "⚠"
            )
            return
        motivo = self._motivo_bloqueio_atualizar_tudo()
        if motivo:
            self._avisar_status_lote(motivo, "⚠")
            return
        lista = getattr(self, "_ticker_list", None)
        alvos = list(lista.get_tickers()) if lista is not None else []
        reference_date = self._data_referencia()
        aquisicao = getattr(self, "_aquisicao_documentos", None)
        aquisicao_titulos = getattr(self, "_aquisicao_titulos", None)
        deduplicar = getattr(self, "_deduplicar_documentos", None)
        resumo = self._recursos_resumo_watchlist()
        noticias = self._recursos_noticias_watchlist()
        aquisicao_noticias = getattr(self, "_aquisicao_noticias", None)
        deduplicar_noticias = getattr(self, "_deduplicar_noticias", None)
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
                selecao=selecao,
                aquisicao_noticias=aquisicao_noticias,
                deduplicar_noticias=deduplicar_noticias,
                noticias=noticias,
            )

        background = getattr(self, "_background", None)
        if background is None:
            return
        background.submit(
            trabalho,
            grupo=GRUPO,
            politica=POLITICA,
            cancelavel=True,
            limite_inatividade_s=LIMITE_INATIVIDADE_LOTE_S,
            ao_progresso=self._ao_progresso_lote_watchlist,
            ao_erro=self._ao_erro_lote_watchlist,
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
        """Agenda a recarga dos painéis e reporta o desfecho agregado."""
        self.after(
            0,
            lambda: self._recarregar_painel_apos_lote_watchlist(resultado),
        )
        if getattr(evento, "outcome", None) is not Outcome.SUCESSO:
            return
        mensagem, icone = mensagem_lote_documentos(resultado)
        self._flash_status(mensagem, icone)
