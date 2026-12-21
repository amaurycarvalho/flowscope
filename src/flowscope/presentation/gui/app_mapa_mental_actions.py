"""Ações da sub-aba "Mapa Mental" e integração com o lote da watchlist."""

from __future__ import annotations

import logging

from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.presentation.gui.background.events import Outcome
from flowscope.presentation.gui.mapa_mental_aux import (
    ContextoNulo,
    EventoNulo,
    copiar_mapa,
)
from flowscope.presentation.gui.mapa_mental_job import (
    GRUPO,
    POLITICA,
    executar_atualizacao_mapa,
)
from flowscope.presentation.gui.mapa_mental_mensagens import (
    mensagem_resultado_mapa,
)

logger = logging.getLogger("flowscope")


class MapaMentalActionsMixin:
    """Submete a atualização manual do mapa e aplica o desfecho na GUI."""

    def _recarregar_mapa_apos_avaliacoes(self: MapaMentalActionsMixin) -> None:
        """Atualiza a seção do Mapa Mental do ticker atual após avaliações."""
        painel = getattr(self, "_mapa_mental_panel", None)
        if painel is not None:
            painel.recarregar()

    def _mapa_mental_em_andamento(self: MapaMentalActionsMixin) -> bool:
        """Indica se existe job de mapa mental ativo."""
        background = getattr(self, "_background", None)
        return bool(
            background is not None
            and callable(getattr(background, "tem_ativo", None))
            and background.tem_ativo(GRUPO)
        )

    def _adaptadores_mapa(
        self: MapaMentalActionsMixin,
    ) -> object | None:
        """Obtém os adaptadores do mapa mental, com ou sem lazy wiring."""
        adaptadores = getattr(self, "_mapa_mental_adapters", None)
        if adaptadores is not None:
            return adaptadores
        montar = getattr(self, "_adaptadores_mapa_mental", None)
        if callable(montar):
            try:
                adaptadores = montar()
            except Exception:
                logger.warning("Falha ao obter adaptadores do mapa mental", exc_info=True)
                return None
        return adaptadores

    def _atualizar_mapa_mental(self: MapaMentalActionsMixin) -> None:
        """Submete a atualização manual do mapa do ticker apresentado."""
        painel = getattr(self, "_mapa_mental_panel", None)
        if painel is None:
            return
        adaptadores = self._adaptadores_mapa()
        caso_uso = getattr(adaptadores, "atualizar", None)
        ticker = self._ticker_apresentado() if callable(
            getattr(self, "_ticker_apresentado", None)
        ) else getattr(self, "_ticker_selecionado", None)
        if caso_uso is None or not ticker or self._mapa_mental_em_andamento():
            return
        if not painel.atualizar_habilitado():
            return
        background = getattr(self, "_background", None)
        geracao = getattr(self, "_mapa_mental_geracao", 0) + 1
        self._mapa_mental_geracao = geracao
        painel.definir_atualizando(True)
        self._set_status_mapa("Atualizando mapa mental…")
        if background is None:
            resultado = executar_atualizacao_mapa(
                ContextoNulo(), caso_uso, ticker
            )
            self._finalizar_mapa_mental(
                EventoNulo(), ticker, geracao, resultado
            )
            return
        estado: dict[str, ResultadoMapa | None] = {"resultado": None}

        def trabalho(ctx: object) -> None:
            from flowscope.presentation.composicao import bloqueio_de_escrita

            with bloqueio_de_escrita():
                estado["resultado"] = executar_atualizacao_mapa(
                    ctx, caso_uso, ticker
                )

        background.submit(
            trabalho,
            grupo=GRUPO,
            politica=POLITICA,
            cancelavel=True,
            ao_progresso=self._tratar_progresso_mapa_mental,
            ao_resultado=lambda evento: (estado.__setitem__("resultado", evento.valor)),
            ao_erro=lambda evento: self._interromper_mapa_mental(evento),
            ao_termino=lambda evento: self._finalizar_mapa_mental(
                evento, ticker, geracao, estado["resultado"]
            ),
        )

    def _set_status_mapa(
        self: MapaMentalActionsMixin, mensagem: str, icone: str = ""
    ) -> None:
        """Atualiza o status tolerando hosts sem statusbar."""
        setter = getattr(self, "_set_status", None)
        if callable(setter):
            setter(mensagem, icone)

    def _tratar_progresso_mapa_mental(
        self: MapaMentalActionsMixin, evento: object
    ) -> None:
        """Traduz o progresso do job para a barra de status."""
        detalhe = getattr(evento, "detalhe", "") or "Atualizando mapa mental…"
        atual = getattr(evento, "atual", 0) or 0
        total = getattr(evento, "total", 1) or 1
        presenter = getattr(self, "_presenter", None)
        if presenter is not None and callable(
            getattr(presenter, "on_progress", None)
        ):
            presenter.on_progress(atual, total, detalhe)
        else:
            self._set_status_mapa(detalhe)

    def _interromper_mapa_mental(
        self: MapaMentalActionsMixin, evento: object
    ) -> None:
        """Restaura o botão quando o job termina com erro inesperado."""
        painel = getattr(self, "_mapa_mental_panel", None)
        if painel is not None:
            painel.definir_atualizando(False)
        self._set_status_mapa("Falha ao atualizar o mapa mental.", "⚠")

    def _escopo_mapa_alterado(
        self: MapaMentalActionsMixin, ticker: str, geracao: int
    ) -> bool:
        """Indica se o ticker ou a geração do job não são mais os correntes."""
        atual = None
        getter = getattr(self, "_ticker_apresentado", None)
        if callable(getter):
            atual = getter()
        else:
            atual = getattr(self, "_ticker_selecionado", None)
        return atual != ticker or getattr(self, "_mapa_mental_geracao", geracao) != geracao

    def _finalizar_mapa_mental(
        self: MapaMentalActionsMixin,
        evento: object,
        ticker: str,
        geracao: int,
        resultado: ResultadoMapa | None,
    ) -> None:
        """Aplica o desfecho no painel, preservando o cache em falha."""
        painel = getattr(self, "_mapa_mental_panel", None)
        if painel is not None:
            painel.definir_atualizando(False)
        outcome = getattr(evento, "outcome", Outcome.SUCESSO)
        sucesso = outcome is Outcome.SUCESSO
        if resultado is None and not sucesso:
            texto, icone = mensagem_resultado_mapa(None, sucesso_job=False)
            self._set_status_mapa(texto, icone)
            return
        if self._escopo_mapa_alterado(ticker, geracao):
            return
        if (
            getattr(resultado, "status", None) is StatusMapa.ATUALIZADO
            and painel is not None
        ):
            painel.carregar(ticker)
        texto, icone = mensagem_resultado_mapa(resultado, sucesso_job=sucesso)
        self._set_status_mapa(texto, icone)

    def _copiar_mapa_mental(
        self: MapaMentalActionsMixin, texto: str
    ) -> None:
        """Copia o Markdown do mapa com pyxclip e fallback Tk."""
        copiar_mapa(texto, self)

