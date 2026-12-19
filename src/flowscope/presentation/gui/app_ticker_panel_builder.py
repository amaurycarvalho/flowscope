"""Construção dos painéis das sub-abas da Análise do Ticker."""

import tkinter as tk

from flowscope.presentation.gui.charts.document_tree_panel import DocumentTreePanel
from flowscope.presentation.gui.charts.dominance_timeline import DominanceTimelineChart
from flowscope.presentation.gui.charts.financial_flow_panel import FinancialFlowPanel
from flowscope.presentation.gui.charts.fundamental_evolution_panel import (
    FundamentalEvolutionPanel,
)
from flowscope.presentation.gui.charts.mapa_mental_panel import MapaMentalPanel
from flowscope.presentation.gui.charts.price_range_panel import PriceRangePanel


def build_ticker_panel(host: object, name: str, frame: tk.Misc) -> None:
    """Constrói o painel correspondente à folha da Análise do Ticker."""
    if name == "Dominância":
        host._dominance_timeline = DominanceTimelineChart(
            frame, copy_chart_callback=host._copy_chart,
        )
        host._dominance_timeline.frame.pack(fill=tk.BOTH, expand=True)
    elif name == "Amplitude de Preço":
        host._price_range_panel = PriceRangePanel(
            frame, copy_chart_callback=host._copy_chart,
        )
        host._price_range_panel.frame.pack(fill=tk.BOTH, expand=True)
    elif name == "Fluxo Financeiro":
        host._financial_flow_panel = FinancialFlowPanel(
            frame, copy_chart_callback=host._copy_chart,
            summary_callback=host._on_flow_summary,
        )
        host._financial_flow_panel.frame.pack(fill=tk.BOTH, expand=True)
    elif name == "Fundamentos":
        host._fundamental_evolution_panel = FundamentalEvolutionPanel(
            frame, copy_chart_callback=host._copy_chart,
        )
        host._fundamental_evolution_panel.frame.pack(fill=tk.BOTH, expand=True)
    elif name == "Documentos":
        documentos = host._adaptadores_documentos()
        renda_fixa = host._adaptadores_renda_fixa()
        host._documents_panel = DocumentTreePanel(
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
            status_callback=getattr(host, "_set_status", None),
            acquire_callback=getattr(host, "_adquirir_documentos", None),
            config_callback=getattr(host, "_abrir_config_llm", None),
            config_port=getattr(host, "_llm_config", None),
            model_changed_callback=getattr(
                host, "_on_provider_changed", None
            ),
            resumir_callback=getattr(
                host, "_resumir_documentos_pendentes", None
            ),
            resumir_ativo_callback=getattr(
                host, "_resumos_em_andamento", None
            ),
            icon_loader=getattr(host, "_load_icon", None),
        )
        host._documents_panel.frame.pack(fill=tk.BOTH, expand=True)
    elif name == "Mapa Mental":
        mapa = host._adaptadores_mapa_mental()
        host._mapa_mental_panel = MapaMentalPanel(
            frame,
            store=mapa.store,
            update_callback=getattr(
                host, "_atualizar_mapa_mental", None
            ),
            copy_callback=getattr(host, "_copiar_mapa_mental", None),
            llm_available=mapa.llm_available,
            config_callback=getattr(host, "_abrir_config_llm", None),
            config_port=getattr(host, "_llm_config", None),
            model_changed_callback=getattr(
                host, "_on_provider_changed", None
            ),
            status_callback=getattr(host, "_set_status", None),
            icon_loader=getattr(host, "_load_icon", None),
            avaliacao_store=getattr(host, "_fundamental_rating_store", None),
        )
        host._mapa_mental_panel.frame.pack(fill=tk.BOTH, expand=True)
