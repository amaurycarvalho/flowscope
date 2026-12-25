"""Diálogo modal de acompanhamento da migração automática de dados."""

from __future__ import annotations

import tkinter as tk

from flowscope.application.migracao_automatica import EventoProgressoMigracao
from flowscope.presentation.gui.background.events import Outcome
from flowscope.presentation.gui.migracao_dialog_view import MigracaoDialogView


class MigracaoDialog(tk.Toplevel):
    """Exibe log passo a passo e progresso da migração em diálogo modal."""

    def __init__(
        self: MigracaoDialog,
        parent: tk.Misc,
        *,
        total: int = 1,
        auto_fechar_ms: int = 1500,
    ) -> None:
        """Constrói o diálogo oculto até a chamada explícita de exibição."""
        super().__init__(parent)
        self.title("Migração de dados")
        self._total = max(int(total), 1)
        self._auto_fechar_ms = max(int(auto_fechar_ms), 0)
        self._falhou = False
        self._finalizado = False
        self._sucesso_final: bool | None = None
        self._oculto = False
        self._after_fechar: str | None = None
        self._view = MigracaoDialogView(
            self,
            self._total,
            on_fechar=self._fechar,
            on_segundo_plano=self._continuar_em_segundo_plano,
        )
        self.protocol("WM_DELETE_WINDOW", self._continuar_em_segundo_plano)
        self.withdraw()

    def mostrar_modal(self: MigracaoDialog) -> None:
        """Exibe e torna o diálogo modal, tolerando janela ainda não mapeada."""
        if self._finalizado:
            return
        try:
            if not self.winfo_exists():
                return
            self.deiconify()
            self.lift()
            self.transient(self.master)
            self.update_idletasks()
        except tk.TclError:
            return
        self._tentar_grab(0)

    def _tentar_grab(self: MigracaoDialog, tentativa: int) -> None:
        """Tenta aplicar o grab modal algumas vezes durante a abertura."""
        if self._finalizado or self._oculto:
            return
        try:
            self.grab_set()
        except tk.TclError:
            if tentativa < 5:
                self.after(100, lambda: self._tentar_grab(tentativa + 1))

    def registrar_evento(self: MigracaoDialog, evento: EventoProgressoMigracao) -> None:
        """Registra um evento de progresso no log e atualiza a barra."""
        if self._finalizado:
            return
        if evento.nivel == "error":
            self._falhou = True
        self._total = self._view.atualizar_progresso(
            evento.atual, evento.total
        )[1]
        self._view.status_var.set(evento.mensagem)
        self._view.adicionar_linha(evento.mensagem, evento.nivel)

    def registrar_linha(
        self: MigracaoDialog, mensagem: str, nivel: str = "info"
    ) -> None:
        """Adiciona uma linha avulsa ao log inteligível."""
        if self._finalizado:
            return
        if nivel == "error":
            self._falhou = True
        self._view.adicionar_linha(mensagem, nivel)

    def concluir(self: MigracaoDialog, outcome: Outcome | None = None) -> None:
        """Finaliza o acompanhamento, mantendo o resumo em falha ou bloqueio."""
        if self._finalizado:
            return
        sucesso = self._concluiu_com_sucesso(outcome)
        self._sucesso_final = sucesso
        self._finalizado = True
        if not sucesso:
            self._mostrar_pendencias(outcome)
            return
        self._view.atualizar_progresso(self._total, self._total)
        self._view.status_var.set("Migração concluída.")
        self._view.btn_fechar.config(state=tk.NORMAL)
        self._view.btn_segundo.pack_forget()
        if self._auto_fechar_ms <= 0:
            self._fechar()
            return
        self._after_fechar = self.after(
            self._auto_fechar_ms, self._fechar_se_existir
        )

    def _concluiu_com_sucesso(
        self: MigracaoDialog, outcome: Outcome | None
    ) -> bool:
        """Indica se o término pode fechar automaticamente o diálogo."""
        return not self._falhou and outcome in (None, Outcome.SUCESSO)

    def _mostrar_pendencias(
        self: MigracaoDialog, outcome: Outcome | None
    ) -> None:
        """Mantém o diálogo aberto com o resumo de falha ou bloqueio."""
        self._view.status_var.set("Migração concluída com pendências.")
        if outcome not in (None, Outcome.SUCESSO):
            self._view.adicionar_linha(
                f"Execução encerrada: {outcome.value}.", "error"
            )
        if not self._falhou:
            self._view.adicionar_linha(
                "A migração não foi concluída integralmente; o legado foi preservado.",
                "error",
            )
        self._view.btn_fechar.config(state=tk.NORMAL)
        self._view.btn_segundo.pack_forget()

    def _fechar_se_existir(self: MigracaoDialog) -> None:
        """Fecha o diálogo após o atraso apenas se ele ainda existir."""
        self._after_fechar = None
        try:
            if self.winfo_exists():
                self._fechar()
        except tk.TclError:
            pass

    def _continuar_em_segundo_plano(self: MigracaoDialog) -> None:
        """Oculta o diálogo sem interromper a migração em andamento."""
        if self._finalizado:
            self._fechar()
            return
        self._oculto = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.withdraw()

    def _fechar(self: MigracaoDialog) -> None:
        """Cancela fechamento agendado, libera o grab e destrói a janela."""
        if self._after_fechar is not None:
            try:
                self.after_cancel(self._after_fechar)
            except tk.TclError:
                pass
            self._after_fechar = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass


__all__ = ["MigracaoDialog"]
