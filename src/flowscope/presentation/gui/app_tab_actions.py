"""Ações relacionadas a abas, resumos e indicadores da interface."""

import tkinter as tk

from flowscope.application.llm_config_port import LLMConfigPort
from flowscope.presentation.gui.app_indicators import (
    build_extra_indicator_lines,
    build_full_indicator_lines,
    build_indicator_lines,
    insert_indicators,
)
from flowscope.presentation.gui.app_tabs import (
    ABOUT_TAB,
    CHAT_AI_TAB,
    FERIADOS_TAB,
    resolve_ticker_subtab,
)
from flowscope.presentation.gui.llm.config_dialog import LLMConfigDialog


class TabActionsMixin:
    """Lida com eventos de abas, resumos e formatação de indicadores."""

    #: Porta de configuração da LLM; injetada pelo composition root.
    _llm_config: LLMConfigPort | None = None

    def _current_tabs(self: "TabActionsMixin") -> tuple[str, str] | None:
        try:
            main_tab = self._main_notebook.tab(self._main_notebook.select(), "text")
            if main_tab in (ABOUT_TAB, CHAT_AI_TAB, FERIADOS_TAB):
                return main_tab, main_tab
            if main_tab == "Análise Geral":
                sub_tab = self._general_notebook.tab(self._general_notebook.select(), "text")
            else:
                sub_tab = resolve_ticker_subtab(self)
            return main_tab, sub_tab
        except tk.TclError:
            return None

    def _on_tab_changed(self: "TabActionsMixin", event: tk.Event | None = None) -> None:
        tabs = self._current_tabs()
        if tabs is None:
            return
        main_tab, sub_tab = tabs
        self._sync_tokens_visibility(main_tab)
        if main_tab == ABOUT_TAB:
            self._aplicar_aba_sobre()
        elif main_tab == CHAT_AI_TAB:
            self._aplicar_aba_chat(main_tab, sub_tab)
        elif main_tab == FERIADOS_TAB:
            self._aplicar_aba_feriados(main_tab)
        else:
            self._aplicar_aba_generica(main_tab, sub_tab)

    def _sync_tokens_visibility(self: "TabActionsMixin", main_tab: str) -> None:
        """Exibe o rótulo de tokens somente na aba "Chat AI"."""
        mostrar = getattr(self, "_mostrar_tokens", None)
        if mostrar is not None:
            mostrar(main_tab == CHAT_AI_TAB)

    def _aplicar_aba_sobre(self: "TabActionsMixin") -> None:
        """Atualiza a orientação e a verificação de versão na aba "Sobre"."""
        self._prefs["last_tab"] = ABOUT_TAB
        content = self._tab_content.get((ABOUT_TAB, ABOUT_TAB))
        if content:
            self._orientation_panel.set_content(*content)
        self._verificar_nova_versao()
        painel = getattr(self, "_about_panel", None)
        atualizar = getattr(painel, "refresh_diagnostics", None)
        if callable(atualizar):
            atualizar()

    def _aplicar_aba_chat(
        self: "TabActionsMixin", main_tab: str, sub_tab: str
    ) -> None:
        """Atualiza a orientação, os botões e o estado da aba "Chat AI"."""
        self._prefs["last_tab"] = main_tab
        content = self._tab_content.get((CHAT_AI_TAB, CHAT_AI_TAB))
        if content:
            self._orientation_panel.set_content(*content)
        self._sync_fundamental_refresh_visibility(main_tab, sub_tab)
        self._sync_copy_button_for_tab(main_tab, sub_tab)
        self._reavaliar_chat_llm()

    def _aplicar_aba_feriados(self: "TabActionsMixin", main_tab: str) -> None:
        """Atualiza a orientação da aba de feriados e oculta ações alheias."""
        self._prefs["last_tab"] = main_tab
        content = self._tab_content.get((FERIADOS_TAB, FERIADOS_TAB))
        if content:
            self._orientation_panel.set_content(*content)
        self._sync_fundamental_refresh_visibility(main_tab, main_tab)
        self._sync_copy_button_for_tab(main_tab, main_tab)

    def _aplicar_aba_generica(
        self: "TabActionsMixin", main_tab: str, sub_tab: str
    ) -> None:
        """Atualiza gráfico, contadores e orientação de uma aba comum."""
        chart = self._resolve_chart(main_tab, sub_tab)
        if chart is not None and self._deve_atualizar(chart):
            self._do_update(chart)
        if self._current_data:
            self._update_ticker_counter()
        content = self._tab_content.get((main_tab, sub_tab))
        if content:
            self._orientation_panel.set_content(*content)
        self._prefs["last_tab"] = main_tab
        self._prefs["last_subtab"] = sub_tab
        self._sync_fundamental_refresh_visibility(main_tab, sub_tab)
        self._sync_copy_button_for_tab(main_tab, sub_tab)

    def _sync_copy_button_for_tab(
        self: "TabActionsMixin", main_tab: str, sub_tab: str
    ) -> None:
        """Habilita a cópia na sub-aba Documentos e na aba "Chat AI".

        Nas demais abas, restaura o estado conforme a existência de dados. Um
        bloqueio global em andamento (``_button_states``) não é sobrescrito.
        """
        botao = getattr(self, "_copy_data_btn", None)
        if botao is None or getattr(self, "_button_states", None):
            return
        em_documentos = (main_tab, sub_tab) == ("Análise do Ticker", "Documentos")
        em_noticias = (main_tab, sub_tab) == ("Análise Geral", "Notícias")
        em_mapa = (main_tab, sub_tab) == ("Análise do Ticker", "Mapa Mental")
        em_chat = main_tab == CHAT_AI_TAB
        if em_mapa:
            botao.config(state=tk.DISABLED)
        elif em_documentos or em_noticias or em_chat or getattr(self, "_current_data", None):
            botao.config(state=tk.NORMAL)
        else:
            botao.config(state=tk.DISABLED)

    def _sync_fundamental_refresh_visibility(
        self: "TabActionsMixin", main_tab: str, sub_tab: str
    ) -> None:
        """Exibe o botão de atualização de fundamentos só na sub-aba Fundamentos."""
        button = getattr(self, "_fundamental_refresh_btn", None)
        if button is None:
            return
        self._ticker_list.set_action_button_visible(
            button, (main_tab, sub_tab) == ("Análise Geral", "Fundamentos")
        )

    def _deve_atualizar(self: "TabActionsMixin", chart: object) -> bool:
        """Indica se o painel deve ser atualizado mesmo sem dados da B3.

        As sub-abas de evolução dos fundamentos e de documentos leem apenas
        caches locais e por isso são atualizadas independentemente de haver
        carga B3 corrente.
        """
        if self._current_data:
            return True
        return chart in (
            getattr(self, "_fundamental_evolution_panel", None),
            getattr(self, "_documents_panel", None),
            getattr(self, "_mapa_mental_panel", None),
            getattr(self, "_noticias_panel", None),
            getattr(self, "_performance_panel", None),
        )

    @staticmethod
    def _select_tab(notebook: object, texto: str) -> bool:
        """Seleciona a sub-aba com o texto informado, se existir."""
        try:
            for indice in range(notebook.index("end")):
                if notebook.tab(indice, "text") == texto:
                    notebook.select(indice)
                    return True
        except tk.TclError:
            return False
        return False

    def _on_fundamental_ticker_selected(self: "TabActionsMixin", ticker: str) -> None:
        """Atualiza o ticker apresentado nas sub-abas da Análise do Ticker."""
        if ticker:
            self._ticker_selecionado = ticker
            painel = getattr(self, "_mapa_mental_panel", None)
            if painel is not None:
                painel.carregar(ticker)

    def _abrir_config_llm(self: "TabActionsMixin") -> None:
        """Abre o diálogo de configuração de LLM, reavaliando ao salvar."""

        def _on_saved() -> None:
            self._on_provider_changed()

        LLMConfigDialog(
            self, config_port=self._llm_config, on_saved=_on_saved
        )

    def _on_provider_changed(self: "TabActionsMixin") -> None:
        """Recarrega os seletores de modelo e reavalia chat e resumos."""
        self._recarregar_seletores_modelo()
        self._reavaliar_chat_llm()
        for nome in ("_documents_panel", "_noticias_panel"):
            painel = getattr(self, nome, None)
            if painel is None:
                continue
            reabilitar = getattr(painel, "reabilitar_guidance", None)
            if callable(reabilitar):
                reabilitar()
            else:
                painel.refresh_resumir_button()
        painel_mapa = getattr(self, "_mapa_mental_panel", None)
        if painel_mapa is not None:
            painel_mapa.refresh_button_state()

    def _recarregar_seletores_modelo(self: "TabActionsMixin") -> None:
        """Recarrega o combobox de modelo ativo de cada painel."""
        for nome in (
            "_chat_panel",
            "_documents_panel",
            "_mapa_mental_panel",
            "_noticias_panel",
        ):
            painel = getattr(self, nome, None)
            seletor = getattr(painel, "_model_selector", None)
            if seletor is not None:
                seletor.recarregar()

    def _reavaliar_chat_llm(self: "TabActionsMixin") -> None:
        """Reavalia o estado de configuração do painel de chat."""
        painel = getattr(self, "_chat_panel", None)
        if painel is not None:
            painel.avaliar_estado()

    def _on_fundamental_row_activated(self: "TabActionsMixin", ticker: str) -> None:
        """Abre a Análise do Ticker mantendo a sub-aba nela ativa."""
        if not ticker:
            return
        self._ticker_selecionado = ticker
        self._select_tab(self._main_notebook, "Análise do Ticker")

    def _show_summary(self: "TabActionsMixin", main_tab: str, sub_tab: str,
                      expected_main: str, expected_sub: str,
                      title: str, content_key: tuple[str, str], summary: str) -> None:
        if main_tab != expected_main or sub_tab != expected_sub:
            return
        body = self._tab_content.get(content_key, ("", []))[1]
        self._orientation_panel.set_content(
            title,
            body + [("\n\n---\n\n" + summary, "")],
        )

    def _on_quadrant_summary(self: "TabActionsMixin", summary: str) -> None:
        try:
            tabs = self._current_tabs()
            if tabs is None:
                return
            self._show_summary(
                *tabs, "Análise Geral", "Quadrantes",
                "Quadrantes — CLV vs VWAP Distance",
                ("Análise Geral", "Quadrantes"), summary,
            )
        except (tk.TclError, KeyError):
            pass

    def _on_flow_summary(self: "TabActionsMixin", summary: str) -> None:
        try:
            tabs = self._current_tabs()
            if tabs is None:
                return
            self._show_summary(
                *tabs, "Análise do Ticker", "Fluxo Financeiro",
                "Fluxo Financeiro — Daily Money Flow",
                ("Análise do Ticker", "Fluxo Financeiro"), summary,
            )
        except (tk.TclError, KeyError):
            pass

    def _update_ticker_counter(self: "TabActionsMixin") -> None:
        all_listbox = self._ticker_list.get_all_listbox_tickers()
        n_total = len(all_listbox)
        filtro = getattr(self, "_filtro_fundamental", None)
        if filtro is not None and not filtro.vazio:
            calcular = getattr(self, "_tickers_ativos", None)
            ativos = calcular() if callable(calcular) else []
            self._ticker_list.set_counter(
                f"Exibindo {len(ativos)} de {n_total} ativos"
            )
            return
        if n_total > 0:
            self._ticker_list.set_counter(f"Tickers ({n_total})")

    def _format_selected_indicators(
        self: "TabActionsMixin", text_w: tk.Text, ticker: str, data: dict, keys: tuple[str, ...],
    ) -> None:
        all_inds = data.get("all_indicators", {})
        if isinstance(all_inds, dict) and "_ticker" not in all_inds:
            data = dict(data)
            data["_ticker"] = ticker
        lines = build_indicator_lines(data, keys)
        insert_indicators(text_w, lines)

    def _format_all_indicators(self: "TabActionsMixin", text_w: tk.Text, ticker: str, data: dict) -> None:
        keys = (
            "range", "range_percentual", "typical_price", "median_price",
            "weighted_close", "clv", "money_flow_multiplier",
            "money_flow_volume", "buying_pressure", "selling_pressure",
            "average_trade_size", "average_financial_ticket",
            "daily_efficiency", "dominance_score", "financial_density",
            "trade_density", "volume_density", "vwap_distance",
        )
        lines = build_full_indicator_lines(data, keys)
        insert_indicators(text_w, lines)
        insert_indicators(text_w, build_extra_indicator_lines(data))
