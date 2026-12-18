"""Construção das abas e restauração do estado do layout da interface."""

import logging
import tkinter as tk
from tkinter import ttk

from flowscope.presentation.gui.app_tabs import (
    ABOUT_TAB,
    CHAT_AI_TAB,
    ENABLED_TABS,
    FERIADOS_TAB,
    TAB_CONFIGS,
)
from flowscope.presentation.gui.app_wiring import (
    AdaptadoresDocumentos,
    AdaptadoresMapaMental,
    AdaptadoresNoticias,
    AdaptadoresRendaFixa,
    montar_adaptadores_documentos,
    montar_adaptadores_mapa_mental,
    montar_adaptadores_noticias,
    montar_adaptadores_renda_fixa,
)
from flowscope.presentation.gui.charts.correlation_network_panel import (
    CorrelationNetworkPanel,
)
from flowscope.presentation.gui.charts.document_tree_panel import DocumentTreePanel
from flowscope.presentation.gui.charts.dominance_ranking import DominanceRankingChart
from flowscope.presentation.gui.charts.dominance_timeline import DominanceTimelineChart
from flowscope.presentation.gui.charts.feriados_panel import FeriadosPanel
from flowscope.presentation.gui.charts.financial_flow_panel import FinancialFlowPanel
from flowscope.presentation.gui.charts.fundamental_evolution_panel import (
    FundamentalEvolutionPanel,
)
from flowscope.presentation.gui.charts.fundamental_table import FundamentalTablePanel
from flowscope.presentation.gui.charts.mapa_mental_panel import MapaMentalPanel
from flowscope.presentation.gui.charts.noticias_panel import NoticiasPanel
from flowscope.presentation.gui.charts.performance_panel import PerformancePanel
from flowscope.presentation.gui.charts.price_range_panel import PriceRangePanel
from flowscope.presentation.gui.charts.quadrant_chart import QuadrantChart
from flowscope.presentation.gui.charts.vwap_hist import VWAPHistChart
from flowscope.presentation.gui.chat.chat_panel import ChatPanel
from flowscope.presentation.gui.widgets.about_panel import AboutPanel

#: Largura mínima (px) do painel esquerdo ao restaurar o divisor principal.
MIN_PAINEL_ESQUERDO = 200

#: Largura mínima (px) do painel direito ao restaurar o divisor principal.
MIN_PAINEL_DIREITO = 80


class TabsLayoutMixin:
    """Constrói as abas de análise e restaura o estado dos separadores."""

    def _build_general_tabs(self: "TabsLayoutMixin") -> None:
        general_fundamental_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(general_fundamental_frame, text="Fundamentos")
        self._fundamental_table = FundamentalTablePanel(
            general_fundamental_frame,
            widths=getattr(self, "_prefs", {}).get("fundamental_column_widths"),
            on_widths_changed=self._on_fundamental_widths_changed,
            on_row_activated=getattr(
                self, "_on_fundamental_row_activated", None
            ),
            on_ticker_selected=getattr(
                self, "_on_fundamental_ticker_selected", None
            ),
        )
        self._fundamental_table.frame.pack(fill=tk.BOTH, expand=True)

        general_vwap_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(general_vwap_frame, text="VWAP")
        self._vwap_chart = VWAPHistChart(general_vwap_frame, copy_chart_callback=self._copy_chart)
        self._vwap_chart.frame.pack(fill=tk.BOTH, expand=True)

        general_quadrantes_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(general_quadrantes_frame, text="Quadrantes")
        self._quadrant_chart = QuadrantChart(
            general_quadrantes_frame,
            copy_chart_callback=self._copy_chart,
            summary_callback=self._on_quadrant_summary,
        )
        self._quadrant_chart.frame.pack(fill=tk.BOTH, expand=True)

        general_dominance_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(general_dominance_frame, text="Dominância do Pregão")
        self._dominance_ranking = DominanceRankingChart(
            general_dominance_frame, copy_chart_callback=self._copy_chart,
        )
        self._dominance_ranking.frame.pack(fill=tk.BOTH, expand=True)

        general_performance_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(
            general_performance_frame, text="Performance"
        )
        self._performance_panel = PerformancePanel(
            general_performance_frame, copy_chart_callback=self._copy_chart,
        )
        self._performance_panel.frame.pack(fill=tk.BOTH, expand=True)

        general_network_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(
            general_network_frame, text="Rede de Correlação"
        )
        self._correlation_network_panel = CorrelationNetworkPanel(
            general_network_frame, copy_chart_callback=self._copy_chart,
        )
        self._correlation_network_panel.frame.pack(fill=tk.BOTH, expand=True)

        general_noticias_frame = ttk.Frame(self._general_notebook)
        self._general_notebook.add(general_noticias_frame, text="Notícias")
        noticias = self._adaptadores_noticias()
        self._noticias_panel = NoticiasPanel(
            general_noticias_frame,
            catalogo_use_case=noticias.catalogo_use_case,
            summary_service=noticias.summary_service,
            text_store=noticias.text_store,
            baixar_vinculo=noticias.baixar_vinculo,
            status_callback=getattr(self, "_set_status", None),
            acquire_callback=getattr(self, "_adquirir_noticias", None),
            config_callback=getattr(self, "_abrir_config_llm", None),
            config_port=getattr(self, "_llm_config", None),
            model_changed_callback=getattr(self, "_on_provider_changed", None),
            resumir_callback=getattr(self, "_resumir_noticias_pendentes", None),
            resumir_ativo_callback=getattr(
                self, "_noticias_resumos_em_andamento", None
            ),
            reference_date_provider=getattr(self, "_data_referencia", None),
            icon_loader=getattr(self, "_load_icon", None),
        )
        self._noticias_panel.frame.pack(fill=tk.BOTH, expand=True)

    def _on_fundamental_widths_changed(self: "TabsLayoutMixin", widths: dict) -> None:
        """Guarda as larguras das colunas para persistir no fechamento."""
        if hasattr(self, "_prefs"):
            self._prefs["fundamental_column_widths"] = widths

    def _build_ticker_tabs(self: "TabsLayoutMixin") -> None:
        ticker_main_frame = ttk.Frame(self._main_notebook)
        self._main_notebook.add(ticker_main_frame, text="Análise do Ticker")

        self._ticker_notebook = ttk.Notebook(ticker_main_frame)
        self._ticker_notebook.pack(fill=tk.BOTH, expand=True)

        for name, *_ in TAB_CONFIGS:
            if name not in ENABLED_TABS:
                continue
            frame = ttk.Frame(self._ticker_notebook)
            self._ticker_notebook.add(frame, text=name)
            if name == "Evolução da Dominância":
                self._dominance_timeline = DominanceTimelineChart(
                    frame, copy_chart_callback=self._copy_chart,
                )
                self._dominance_timeline.frame.pack(fill=tk.BOTH, expand=True)
            elif name == "Amplitude de Preço":
                self._price_range_panel = PriceRangePanel(
                    frame, copy_chart_callback=self._copy_chart,
                )
                self._price_range_panel.frame.pack(fill=tk.BOTH, expand=True)
            elif name == "Fluxo Financeiro":
                self._financial_flow_panel = FinancialFlowPanel(
                    frame, copy_chart_callback=self._copy_chart,
                    summary_callback=self._on_flow_summary,
                )
                self._financial_flow_panel.frame.pack(fill=tk.BOTH, expand=True)
            elif name == "Evolução dos Fundamentos":
                self._fundamental_evolution_panel = FundamentalEvolutionPanel(
                    frame, copy_chart_callback=self._copy_chart,
                )
                self._fundamental_evolution_panel.frame.pack(fill=tk.BOTH, expand=True)
            elif name == "Documentos":
                documentos = self._adaptadores_documentos()
                renda_fixa = self._adaptadores_renda_fixa()
                self._documents_panel = DocumentTreePanel(
                    frame,
                    catalogo_use_case=documentos.catalogo_use_case,
                    summary_service=documentos.summary_service,
                    text_store=documentos.text_store,
                    guidance_service=documentos.guidance_service,
                    titulos_use_case=renda_fixa.consulta,
                    inferencias=renda_fixa.inferencias,
                    inferencia_pendente_callback=(
                        renda_fixa.inferencia.precisa_inferencia
                    ),
                    status_callback=getattr(self, "_set_status", None),
                    acquire_callback=getattr(self, "_adquirir_documentos", None),
                    config_callback=getattr(self, "_abrir_config_llm", None),
                    config_port=getattr(self, "_llm_config", None),
                    model_changed_callback=getattr(
                        self, "_on_provider_changed", None
                    ),
                    resumir_callback=getattr(
                        self, "_resumir_documentos_pendentes", None
                    ),
                    resumir_ativo_callback=getattr(
                        self, "_resumos_em_andamento", None
                    ),
                    icon_loader=getattr(self, "_load_icon", None),
                )
                self._documents_panel.frame.pack(fill=tk.BOTH, expand=True)
            elif name == "Mapa Mental":
                mapa = self._adaptadores_mapa_mental()
                self._mapa_mental_panel = MapaMentalPanel(
                    frame,
                    store=mapa.store,
                    update_callback=getattr(
                        self, "_atualizar_mapa_mental", None
                    ),
                    copy_callback=getattr(self, "_copiar_mapa_mental", None),
                    llm_available=mapa.llm_available,
                    config_callback=getattr(self, "_abrir_config_llm", None),
                    config_port=getattr(self, "_llm_config", None),
                    model_changed_callback=getattr(
                        self, "_on_provider_changed", None
                    ),
                    status_callback=getattr(self, "_set_status", None),
                    icon_loader=getattr(self, "_load_icon", None),
                )
                self._mapa_mental_panel.frame.pack(fill=tk.BOTH, expand=True)

    def _build_feriados_tab(self: "TabsLayoutMixin") -> None:
        """Registra a aba de topo ``Feriados``, sem sub-notebook."""
        frame = ttk.Frame(self._main_notebook)
        self._main_notebook.add(frame, text=FERIADOS_TAB)
        obter_nucleo = getattr(self, "_obter_nucleo", None)
        nucleo = obter_nucleo() if obter_nucleo is not None else None
        service = getattr(getattr(nucleo, "calendar", None), "service", None)
        self._feriados_panel = FeriadosPanel(
            frame,
            service=service,
            status_callback=getattr(self, "_set_status", None),
            icon_loader=getattr(self, "_load_icon", None),
        )
        self._feriados_panel.frame.pack(fill=tk.BOTH, expand=True)

    def _build_chat_tab(self: "TabsLayoutMixin") -> None:
        """Registra a aba de topo única "Chat AI" após a "Análise do Ticker"."""
        chat_frame = ttk.Frame(self._main_notebook)
        self._main_notebook.add(chat_frame, text=CHAT_AI_TAB)
        self._chat_panel = self._criar_chat_panel(chat_frame)
        self._chat_panel.pack(fill=tk.BOTH, expand=True)

    def _adaptadores_documentos(
        self: "TabsLayoutMixin",
    ) -> AdaptadoresDocumentos:
        """Retorna os adaptadores de documentos, montando-os se necessário.

        Em produção o composition root os injeta antes da construção das abas;
        hosts de teste sem wiring montam o grafo sob demanda.
        """
        adaptadores = getattr(self, "_documentos_adapters", None)
        if adaptadores is None:
            adaptadores = montar_adaptadores_documentos()
            self._documentos_adapters = adaptadores
        return adaptadores

    def _adaptadores_mapa_mental(
        self: "TabsLayoutMixin",
    ) -> AdaptadoresMapaMental:
        """Retorna os adaptadores do mapa mental, montando-os se necessário."""
        adaptadores = getattr(self, "_mapa_mental_adapters", None)
        if adaptadores is None:
            adaptadores = montar_adaptadores_mapa_mental(
                documentos=self._adaptadores_documentos(),
                noticias=self._adaptadores_noticias(),
            )
            self._mapa_mental_adapters = adaptadores
        return adaptadores

    def _adaptadores_renda_fixa(
        self: "TabsLayoutMixin",
    ) -> AdaptadoresRendaFixa:
        """Retorna os adaptadores de renda fixa, montando-os se necessário."""
        adaptadores = getattr(self, "_renda_fixa_adapters", None)
        if adaptadores is None:
            adaptadores = montar_adaptadores_renda_fixa()
            self._renda_fixa_adapters = adaptadores
        return adaptadores

    def _adaptadores_noticias(
        self: "TabsLayoutMixin",
    ) -> AdaptadoresNoticias:
        """Retorna os adaptadores de notícias, montando-os se necessário."""
        adaptadores = getattr(self, "_noticias_adapters", None)
        if adaptadores is None:
            adaptadores = montar_adaptadores_noticias()
            self._noticias_adapters = adaptadores
        return adaptadores

    def _criar_chat_panel(
        self: "TabsLayoutMixin", parent: tk.Widget
    ) -> ChatPanel:
        """Constrói o painel de chat ligado ao estado da janela principal."""
        documentos = self._adaptadores_documentos()
        renda_fixa = self._adaptadores_renda_fixa()
        mapa = self._adaptadores_mapa_mental()
        painel = ChatPanel(
            parent,
            fundamental_data_provider=lambda: getattr(self, "_fundamental_data", {}),
            watchlist_provider=self._watchlist_provider,
            llm_factory=documentos.llm_factory,
            llm_available=documentos.llm_available,
            catalogo=documentos.catalogo,
            noticias_catalog=self._adaptadores_noticias().catalogo,
            guidance_service=documentos.guidance_service,
            guidance_paths=documentos.guidance_paths,
            titulos=renda_fixa.consulta,
            inferencias=renda_fixa.inferencias,
            titulos_paths=renda_fixa.paths,
            mapa_mental=mapa,
            config_callback=getattr(self, "_abrir_config_llm", None),
            config_port=getattr(self, "_llm_config", None),
            model_changed_callback=getattr(self, "_on_provider_changed", None),
            status_callback=getattr(self, "_set_status", None),
            tokens_callback=getattr(self, "_set_tokens", None),
            token_counter_provider=documentos.token_counter_provider,
            cache_support_provider=documentos.cache_support_provider,
            reference_date_provider=getattr(self, "_reference_date_provider", None),
            context_window_provider=documentos.context_window_provider,
        )
        painel._performance_snapshot_provider = getattr(
            self, "_performance_snapshot_provider", None
        )
        return painel

    def _watchlist_provider(self: "TabsLayoutMixin") -> list[str]:
        """Retorna os tickers exibidos, tolerando hosts sem lista de tickers."""
        lista = getattr(self, "_ticker_list", None)
        if lista is None:
            return []
        return lista.get_tickers()

    def _build_about_tab(self: "TabsLayoutMixin") -> None:
        """Registra a aba "Sobre" logo após a "Análise do Ticker"."""
        about_frame = ttk.Frame(self._main_notebook)
        self._main_notebook.add(about_frame, text=ABOUT_TAB)
        self._about_panel = AboutPanel(
            about_frame,
            icon=self._load_icon("flowscope.png", size=(72, 72)),
            on_open_repository=self._abrir_repositorio,
            on_open_log=self._abrir_log_flowscope,
        )
        self._about_panel.frame.pack(fill=tk.BOTH, expand=True)

    def _restore_tabs(self: "TabsLayoutMixin", last_tab: str, last_subtab: str) -> None:
        try:
            try:
                for i in range(self._main_notebook.index("end")):
                    if self._main_notebook.tab(i, "text") == last_tab:
                        self._main_notebook.select(i)
                        break
                if last_tab in ("Análise Geral", "Análise do Ticker"):
                    notebook = (
                        self._general_notebook
                        if last_tab == "Análise Geral"
                        else self._ticker_notebook
                    )
                    for i in range(notebook.index("end")):
                        if notebook.tab(i, "text") == last_subtab:
                            notebook.select(i)
                            break
            except tk.TclError:
                pass
            self._on_tab_changed()
        except Exception:
            logging.getLogger("flowscope").exception(
                "Falha ao restaurar o estado inicial de abas/painéis"
            )
        finally:
            finalizar = getattr(self, "finalizar_gate", None)
            if finalizar is not None:
                finalizar()

    def _agendar_restauracao_divisor(self: "TabsLayoutMixin") -> None:
        """Agenda a restauração do divisor no primeiro layout útil da janela.

        A largura salva do painel direito é aplicada somente quando o divisor
        já tem largura real (primeiro ``<Configure>`` com layout pronto), para
        que reabrir a aplicação em outra resolução preserve a largura e não a
        posição absoluta do sash.
        """
        largura = getattr(self, "_prefs", {}).get("sash_positions")
        if isinstance(largura, bool) or not isinstance(largura, int) or largura <= 0:
            return
        self._largura_direita_pendente = largura
        self._divisor_restaurado = False
        try:
            self._divisor_configure_id = self.bind(
                "<Configure>", self._on_configure_restaurar_divisor, add="+"
            )
        except tk.TclError:
            self._divisor_configure_id = None

    def _on_configure_restaurar_divisor(
        self: "TabsLayoutMixin", event: tk.Event
    ) -> None:
        """Aplica a largura salva uma única vez, quando o layout tem largura."""
        if getattr(self, "_divisor_restaurado", False):
            self._desvincular_configure_divisor()
            return
        painel = getattr(self, "_main_pw", None)
        if painel is None:
            return
        self.update_idletasks()
        if painel.winfo_width() <= 1:
            return
        self._restore_sashes(self._largura_direita_pendente)
        self._divisor_restaurado = True
        self._desvincular_configure_divisor()

    def _desvincular_configure_divisor(self: "TabsLayoutMixin") -> None:
        funcid = getattr(self, "_divisor_configure_id", None)
        if funcid is None:
            return
        try:
            self.unbind("<Configure>", funcid)
        except tk.TclError:
            pass
        self._divisor_configure_id = None

    def _restore_sashes(self: "TabsLayoutMixin", largura_direita: int) -> None:
        """Posiciona o divisor para que o painel direito tenha a largura salva."""
        try:
            total = self._main_pw.winfo_width()
            if total <= 1:
                return
            x = total - int(largura_direita)
            x = max(MIN_PAINEL_ESQUERDO, min(x, total - MIN_PAINEL_DIREITO))
            if x > 0:
                self._main_pw.sash_place(0, x, 0)
        except tk.TclError:
            pass
