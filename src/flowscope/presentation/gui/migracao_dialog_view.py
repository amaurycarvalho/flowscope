"""Widgets e formatação visual do diálogo de acompanhamento da migração."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

_PREFIXOS_NIVEL = {
    "info": "•",
    "success": "✓",
    "warning": "⚠",
    "error": "✗",
}


class MigracaoDialogView(ttk.Frame):
    """Painel com cabeçalho, progresso, log e botões do diálogo."""

    def __init__(
        self: MigracaoDialogView,
        parent: tk.Misc,
        total: int,
        *,
        on_fechar: Callable[[], None],
        on_segundo_plano: Callable[[], None],
    ) -> None:
        """Constrói o painel e guarda os callbacks dos botões."""
        super().__init__(parent, padding=12)
        self.pack(fill=tk.BOTH, expand=True)
        self._total = max(int(total), 1)
        self._atual = 0
        self._construir_cabecalho()
        self._construir_log()
        self._construir_botoes(on_fechar, on_segundo_plano)
        self.adicionar_linha(
            "Acompanhando a migração automática dos dados legados.", "info"
        )

    def _construir_cabecalho(self: MigracaoDialogView) -> None:
        """Cria título, contador, mensagem corrente e barra de progresso."""
        topo = ttk.Frame(self)
        topo.pack(fill=tk.X)
        ttk.Label(
            topo,
            text="Migração dos dados legados para o banco local",
            font=("TkDefaultFont", 10, "bold"),
        ).pack(side=tk.LEFT)
        self.contador_var = tk.StringVar(value=f"0/{self._total} (0%)")
        ttk.Label(topo, textvariable=self.contador_var).pack(side=tk.RIGHT)
        self.status_var = tk.StringVar(value="Preparando migração...")
        ttk.Label(self, textvariable=self.status_var).pack(
            anchor=tk.W, pady=(6, 4)
        )
        self.progresso = ttk.Progressbar(
            self, mode="determinate", maximum=100
        )
        self.progresso.pack(fill=tk.X, pady=(0, 8))

    def _construir_log(self: MigracaoDialogView) -> None:
        """Cria a caixa de texto rolável do log inteligível."""
        quadro = ttk.Frame(self)
        quadro.pack(fill=tk.BOTH, expand=True)
        self.log = tk.Text(
            quadro,
            height=15,
            width=84,
            wrap="word",
            state=tk.DISABLED,
        )
        rolagem = ttk.Scrollbar(
            quadro, orient=tk.VERTICAL, command=self.log.yview
        )
        self.log.configure(yscrollcommand=rolagem.set)
        self.log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        rolagem.pack(side=tk.RIGHT, fill=tk.Y)
        self.log.tag_configure("info", foreground="#1f2937")
        self.log.tag_configure("success", foreground="#166534")
        self.log.tag_configure("warning", foreground="#92400e")
        self.log.tag_configure("error", foreground="#b91c1c")

    def _construir_botoes(
        self: MigracaoDialogView,
        on_fechar: Callable[[], None],
        on_segundo_plano: Callable[[], None],
    ) -> None:
        """Cria os botões de fechamento e de continuar em background."""
        botoes = ttk.Frame(self)
        botoes.pack(fill=tk.X, pady=(10, 0))
        self.btn_fechar = ttk.Button(
            botoes,
            text="Fechar",
            command=on_fechar,
            state=tk.DISABLED,
        )
        self.btn_fechar.pack(side=tk.RIGHT, padx=2)
        self.btn_segundo = ttk.Button(
            botoes,
            text="Continuar em segundo plano",
            command=on_segundo_plano,
        )
        self.btn_segundo.pack(side=tk.RIGHT, padx=2)

    @property
    def total(self: MigracaoDialogView) -> int:
        """Retorna o total de etapas corrente."""
        return self._total

    def atualizar_progresso(
        self: MigracaoDialogView, atual: int, total: int
    ) -> tuple[int, int]:
        """Atualiza a barra e devolve os valores normalizados de atual/total."""
        self._total = max(int(total or 0), 1)
        self._atual = max(0, min(int(atual or 0), self._total))
        pct = int(self._atual * 100 / self._total)
        self.progresso["value"] = pct
        self.contador_var.set(f"{self._atual}/{self._total} ({pct}%)")
        return self._atual, self._total

    def adicionar_linha(
        self: MigracaoDialogView, mensagem: str, nivel: str
    ) -> None:
        """Insere uma linha no log com prefixo e cor por nível."""
        prefixo = _PREFIXOS_NIVEL.get(nivel, _PREFIXOS_NIVEL["info"])
        tag = nivel if nivel in _PREFIXOS_NIVEL else "info"
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, f"{prefixo} {mensagem}\n", tag)
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)


__all__ = ["MigracaoDialogView"]
