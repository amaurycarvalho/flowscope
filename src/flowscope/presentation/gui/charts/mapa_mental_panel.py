"""Painel da sub-aba "Mapa Mental" com toolbar própria e treeview."""

from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from flowscope.application.fundamental.mapa_mental import (
    montar_arvore_mapa_com_avaliacao,
)
from flowscope.application.llm_config_port import LLMConfigPort
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.domain.mapa_mental import derivar_arvore, renderizar_markdown
from flowscope.presentation.gui.charts.mapa_mental_avaliacao import (
    _ler_mapa,
    ler_avaliacao,
)
from flowscope.presentation.gui.charts.mapa_mental_tree_view import (
    TEXTO_SEM_MAPA,
    MapaMentalTreeView,
)
from flowscope.presentation.gui.llm.model_selector import SeletorModelo
from flowscope.presentation.gui.widgets.tooltip import ToolTip

logger = logging.getLogger("flowscope")

__all__ = [
    "TEXTO_SEM_MAPA",
    "MapaMentalPanel",
    "MapaMentalTreeView",
    "MindMapPanel",
    "MindMapTreeView",
]


class MapaMentalPanel:
    """Painel da sub-aba com toolbar própria e treeview do mapa."""

    def __init__(
        self: MapaMentalPanel,
        parent: tk.Misc,
        *,
        store: MindMapStore,
        update_callback: Callable[[], None] | None = None,
        copy_callback: Callable[[str], None] | None = None,
        llm_available: Callable[[], bool] | None = None,
        config_callback: Callable[[], None] | None = None,
        config_port: LLMConfigPort | None = None,
        model_changed_callback: Callable[[str], None] | None = None,
        status_callback: Callable[[str, str], None] | None = None,
        icon_loader: Callable[[str], object] | None = None,
        avaliacao_store: object | None = None,
        avaliacao_provider: object | None = None,
    ) -> None:
        """Constrói toolbar, treeview e estado do mapa do ticker corrente."""
        self._store = store
        self._avaliacao_store = avaliacao_store or avaliacao_provider
        self._update_callback = update_callback
        self._copy_callback = copy_callback
        self._llm_available = llm_available or (lambda: False)
        self._config_callback = config_callback or (lambda: None)
        self._model_changed_callback = model_changed_callback
        self._status_callback = status_callback
        self._icon_loader = icon_loader
        self._ticker: str | None = None
        self._mapa_markdown = ""
        self._atualizando = False
        self.frame = tk.Frame(parent)
        self._build_toolbar(config_port)
        self._view = MapaMentalTreeView(self.frame)
        self._view.frame.pack(fill=tk.BOTH, expand=True)
        self.carregar(self._ticker)

    def _build_toolbar(
        self: MapaMentalPanel, config_port: LLMConfigPort | None
    ) -> None:
        """Monta a barra com atualização, cópia e seletor de IA."""
        barra = tk.Frame(self.frame)
        barra.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))
        self._atualizar_btn = ttk.Button(
            barra,
            text="Atualizar mapa",
            command=self._on_atualizar,
            state=tk.DISABLED,
        )
        self._atualizar_btn.pack(side=tk.LEFT, padx=2)
        self._copiar_btn = ttk.Button(
            barra,
            text="Copiar mapa",
            command=self._on_copiar,
            state=tk.DISABLED,
        )
        self._copiar_btn.pack(side=tk.LEFT, padx=2)
        self._model_selector = SeletorModelo(
            barra,
            config_port=config_port,
            on_config=self._on_configurar,
            on_changed=self._on_model_changed,
        )
        self._model_selector.pack(side=tk.LEFT, padx=2)
        ToolTip(
            self._atualizar_btn,
            "Gerar ou atualizar o mapa mental com a I.A. a partir do cache",
        )
        ToolTip(self._copiar_btn, "Copiar o mapa mental em Markdown")

    def _on_configurar(self: MapaMentalPanel) -> None:
        """Abre a configuração de IA pelo callback injetado."""
        self._config_callback()

    def _on_model_changed(self: MapaMentalPanel, provider: str) -> None:
        """Notifica a troca de modelo e reavalia o botão de atualização."""
        if self._model_changed_callback is not None:
            self._model_changed_callback(provider)
        self.refresh_button_state()

    def carregar(self: MapaMentalPanel, ticker: str | None) -> None:
        """Carrega o mapa do ticker exclusivamente do cache e da avaliação."""
        self._ticker = ticker.strip().upper() if ticker else None
        self._mapa_markdown = ""
        raiz = None
        if self._ticker is not None:
            mapa = _ler_mapa(self._store, self._ticker)
            resultado, historico = ler_avaliacao(
                getattr(self, "_avaliacao_store", None), self._ticker
            )
            if resultado is not None:
                raiz, self._mapa_markdown = montar_arvore_mapa_com_avaliacao(
                    mapa,
                    resultado,
                    historico,
                    self._ticker,
                    TEXTO_SEM_MAPA if mapa is None else "",
                )
            elif mapa is not None:
                self._mapa_markdown = renderizar_markdown(mapa)
                raiz = derivar_arvore(mapa)
        self._view.popular(raiz, self._ticker, TEXTO_SEM_MAPA)
        self.refresh_button_state()





    def update(
        self: MapaMentalPanel,
        dados: object = None,
        *,
        ticker: str | None = None,
    ) -> None:
        """Atualiza o painel via contrato comum dos gráficos das abas."""
        del dados
        self.carregar(ticker if ticker is not None else self._ticker)

    def recarregar(self: MapaMentalPanel) -> None:
        """Recarrega o mapa do ticker apresentado a partir do cache."""
        self.carregar(self._ticker)

    def texto_markdown(self: MapaMentalPanel) -> str:
        """Retorna o Markdown do mapa em cache, ou vazio se ausente."""
        return self._mapa_markdown

    def atualizar_habilitado(self: MapaMentalPanel) -> bool:
        """Indica se o botão Atualizar mapa deve estar habilitado."""
        if self._ticker is None or self._atualizando:
            return False
        try:
            return bool(self._llm_available())
        except Exception:
            return False

    def copiar_habilitado(self: MapaMentalPanel) -> bool:
        """Indica se o botão Copiar mapa deve estar habilitado."""
        return bool(self._mapa_markdown)

    def refresh_button_state(self: MapaMentalPanel) -> None:
        """Aplica o estado dos botões conforme IA, job e cache."""
        self._atualizar_btn.config(
            state=tk.NORMAL if self.atualizar_habilitado() else tk.DISABLED
        )
        self._copiar_btn.config(
            state=tk.NORMAL if self.copiar_habilitado() else tk.DISABLED
        )

    def refresh_open_button(self: MapaMentalPanel) -> None:
        """Compatibilidade com o bloqueio global: reavalia botões."""
        self.refresh_button_state()

    def refresh_resumir_button(self: MapaMentalPanel) -> None:
        """Compatibilidade com o bloqueio global: reavalia botões."""
        self.refresh_button_state()

    def definir_atualizando(
        self: MapaMentalPanel, atualizando: bool
    ) -> None:
        """Reflete o estado de execução no botão de atualização."""
        self._atualizando = bool(atualizando)
        self.refresh_button_state()

    def _on_atualizar(self: MapaMentalPanel) -> None:
        """Dispara a atualização manual pelo callback injetado."""
        if self._update_callback is not None and self.atualizar_habilitado():
            self._update_callback()

    def _on_copiar(self: MapaMentalPanel) -> None:
        """Copia o Markdown do mapa via callback ou área de transferência Tk."""
        texto = self._mapa_markdown
        if not texto:
            return
        if self._copy_callback is not None:
            self._copy_callback(texto)
            return
        try:
            self.frame.clipboard_clear()
            self.frame.clipboard_append(texto)
            self.frame.update_idletasks()
        except tk.TclError:
            logger.warning(
                "Falha ao copiar mapa mental para a área de transferência"
            )

    def all_buttons(self: MapaMentalPanel) -> list[tk.Widget]:
        """Retorna os controles para o bloqueio global da interface."""
        return [
            self._atualizar_btn,
            self._copiar_btn,
            *self._model_selector.all_buttons(),
        ]


MindMapPanel = MapaMentalPanel
MindMapTreeView = MapaMentalTreeView
