"""Diálogo modal de seleção das etapas do lote "Atualizar tudo"."""

from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from flowscope.presentation.gui.documentos_watchlist_selecao import (
    OPCOES_ATUALIZAR_TUDO,
    SelecaoAtualizarTudo,
)

logger = logging.getLogger("flowscope")

__all__ = ["AtualizarTudoDialog", "SelecaoAtualizarTudo"]


class AtualizarTudoDialog(tk.Toplevel):
    """Diálogo modal OK/Cancelar com os checkboxes de etapas do lote."""

    def __init__(
        self: AtualizarTudoDialog,
        parent: tk.Misc,
        *,
        ia_disponivel: Callable[[], bool] | None = None,
        on_confirm: Callable[[SelecaoAtualizarTudo], None] | None = None,
    ) -> None:
        """Constrói o diálogo com os defaults leves e a disponibilidade de IA."""
        super().__init__(parent)
        self.title("Atualizar tudo")
        self._on_confirm = on_confirm
        self._resultado: SelecaoAtualizarTudo | None = None
        self._ia_disponivel = self._consultar_ia(ia_disponivel)
        self._vars: dict[str, tk.BooleanVar] = {}
        self._checkboxes: dict[str, ttk.Checkbutton] = {}
        self._build()
        self._atualizar_ok()
        self._aplicar_modal(parent)
        self.protocol("WM_DELETE_WINDOW", self._cancelar)

    @staticmethod
    def _consultar_ia(callback: Callable[[], bool] | None) -> bool:
        """Avalia a disponibilidade de IA tolerando falhas do callback."""
        if not callable(callback):
            return False
        try:
            return bool(callback())
        except Exception:
            logger.warning(
                "Falha ao verificar disponibilidade de IA no diálogo",
                exc_info=True,
            )
            return False

    def _aplicar_modal(self: AtualizarTudoDialog, parent: tk.Misc) -> None:
        """Torna o diálogo modal, não redimensionável e com foco inicial."""
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.focus_set()

    def _build(self: AtualizarTudoDialog) -> None:
        """Constrói as checkboxes na ordem definida e os botões."""
        corpo = ttk.Frame(self, padding=10)
        corpo.pack(fill=tk.BOTH, expand=True)
        ttk.Label(corpo, text="Selecione as etapas a executar:").pack(
            anchor=tk.W, pady=(0, 8)
        )
        self._construir_checkboxes(corpo)
        self._construir_botoes(corpo)

    def _construir_checkboxes(self: AtualizarTudoDialog, corpo: ttk.Frame) -> None:
        """Cria uma checkbox por etapa com defaults e estado de IA."""
        padrao = SelecaoAtualizarTudo().limitar_por_ia(self._ia_disponivel)
        for chave, rotulo, requer_ia in OPCOES_ATUALIZAR_TUDO:
            valor = bool(getattr(padrao, chave))
            var = tk.BooleanVar(value=valor)
            estado = tk.DISABLED if requer_ia and not self._ia_disponivel else tk.NORMAL
            caixa = ttk.Checkbutton(
                corpo,
                text=rotulo,
                variable=var,
                state=estado,
                command=self._atualizar_ok,
            )
            caixa.pack(anchor=tk.W, pady=2)
            self._vars[chave] = var
            self._checkboxes[chave] = caixa

    def _construir_botoes(self: AtualizarTudoDialog, corpo: ttk.Frame) -> None:
        """Empacota os botões OK e Cancelar."""
        botoes = ttk.Frame(corpo)
        botoes.pack(fill=tk.X, pady=(10, 0))
        self._btn_ok = ttk.Button(botoes, text="OK", command=self._confirmar)
        self._btn_ok.pack(side=tk.RIGHT, padx=2)
        self._btn_cancel = ttk.Button(
            botoes, text="Cancelar", command=self._cancelar
        )
        self._btn_cancel.pack(side=tk.RIGHT, padx=2)

    def selecao(self: AtualizarTudoDialog) -> SelecaoAtualizarTudo:
        """Lê a seleção corrente dos checkboxes, respeitando a IA indisponível."""
        selecao = SelecaoAtualizarTudo(
            **{chave: bool(var.get()) for chave, var in self._vars.items()}
        )
        return selecao.limitar_por_ia(self._ia_disponivel)

    def _atualizar_ok(self: AtualizarTudoDialog) -> None:
        """Desabilita OK quando nenhuma etapa está marcada."""
        estado = tk.DISABLED if self.selecao().vazia else tk.NORMAL
        self._btn_ok.config(state=estado)

    def _confirmar(self: AtualizarTudoDialog) -> None:
        """Confirma a seleção e fecha o diálogo, se houver etapa marcada."""
        selecao = self.selecao()
        if selecao.vazia:
            return
        self._resultado = selecao
        try:
            if self._on_confirm is not None:
                self._on_confirm(selecao)
        except Exception:
            logger.exception("Falha ao iniciar o lote Atualizar tudo")
            self._resultado = None
            self._avisar_falha_inicio()
        finally:
            self.destroy()

    def _avisar_falha_inicio(self: AtualizarTudoDialog) -> None:
        """Informa na barra de status que o lote não pôde ser iniciado."""
        master = getattr(self, "master", None)
        for nome in ("_set_status", "_flash_status"):
            notificar = getattr(master, nome, None)
            if callable(notificar):
                notificar(
                    "Não foi possível iniciar Atualizar tudo. Consulte os logs.",
                    "⚠",
                )
                return

    def _cancelar(self: AtualizarTudoDialog) -> None:
        """Cancela sem executar nada nem alterar caches."""
        self._resultado = None
        self.destroy()

    @property
    def resultado(self: AtualizarTudoDialog) -> SelecaoAtualizarTudo | None:
        """Retorna a seleção confirmada, ou ``None`` em cancelamento."""
        return self._resultado
