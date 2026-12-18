"""Testes do modelo de seleção e do diálogo de "Atualizar tudo"."""

import os
import tkinter as tk
from tkinter import ttk

import pytest

from flowscope.presentation.gui.documentos_watchlist_dialog import (
    AtualizarTudoDialog,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    OPCOES_ATUALIZAR_TUDO,
    SelecaoAtualizarTudo,
)

needs_display = pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="Test requires a display (no DISPLAY env var)",
)


class TestSelecaoAtualizarTudo:
    def test_defaults_leves_na_ordem_de_exibicao(self):
        selecao = SelecaoAtualizarTudo()
        assert selecao.documentos is True
        assert selecao.noticias is True
        assert selecao.resumos is False
        assert selecao.mapas_mentais is False
        assert selecao.etapas_ativas() == ("documentos", "noticias")
        assert selecao.vazia is False

    def test_vazia_quando_nada_marcado(self):
        selecao = SelecaoAtualizarTudo(
            documentos=False, noticias=False, resumos=False, mapas_mentais=False
        )
        assert selecao.vazia is True
        assert selecao.etapas_ativas() == ()

    def test_ordem_das_opcoes_e_labels(self):
        assert [chave for chave, _rotulo, _ia in OPCOES_ATUALIZAR_TUDO] == [
            "documentos",
            "noticias",
            "resumos",
            "mapas_mentais",
        ]
        labels = [rotulo for _chave, rotulo, _ia in OPCOES_ATUALIZAR_TUDO]
        assert labels == [
            "Documentos — custo leve",
            "Notícias — custo leve",
            "Resumos — custo médio (requer IA)",
            "Mapas mentais — custo alto (requer IA, demorado)",
        ]

    def test_sem_ia_desmarca_etapas_de_ia(self):
        selecao = SelecaoAtualizarTudo(resumos=True, mapas_mentais=True)
        limitada = selecao.limitar_por_ia(False)
        assert limitada.documentos is True
        assert limitada.noticias is True
        assert limitada.resumos is False
        assert limitada.mapas_mentais is False

    def test_com_ia_preserva_etapas_de_ia(self):
        selecao = SelecaoAtualizarTudo(resumos=True, mapas_mentais=True)
        assert selecao.limitar_por_ia(True) == selecao


class TestDialogoAtualizarTudo:
    @needs_display
    def test_opcoes_ordem_labels_e_defaults_sem_ia(self):
        root = tk.Tk()
        try:
            dialog = AtualizarTudoDialog(root, ia_disponivel=lambda: False)
            textos = [
                dialog._checkboxes[chave].cget("text")
                for chave, _rotulo, _ia in OPCOES_ATUALIZAR_TUDO
            ]
            assert textos == [rotulo for _c, rotulo, _ia in OPCOES_ATUALIZAR_TUDO]
            assert dialog.selecao() == SelecaoAtualizarTudo()
            assert dialog._checkboxes["resumos"].instate(["disabled"])
            assert dialog._checkboxes["mapas_mentais"].instate(["disabled"])
            assert not dialog._checkboxes["documentos"].instate(["disabled"])
            assert not dialog._btn_ok.instate(["disabled"])
        finally:
            root.destroy()

    @needs_display
    def test_com_ia_habilita_resumos_e_mapas_desmarcados(self):
        root = tk.Tk()
        try:
            dialog = AtualizarTudoDialog(root, ia_disponivel=lambda: True)
            assert not dialog._checkboxes["resumos"].instate(["disabled"])
            assert not dialog._checkboxes["mapas_mentais"].instate(["disabled"])
            assert dialog._vars["resumos"].get() is False
            assert dialog._vars["mapas_mentais"].get() is False
        finally:
            root.destroy()

    @needs_display
    def test_ok_desabilita_sem_selecao(self):
        root = tk.Tk()
        try:
            dialog = AtualizarTudoDialog(root, ia_disponivel=lambda: False)
            dialog._vars["documentos"].set(False)
            dialog._vars["noticias"].set(False)
            dialog._atualizar_ok()
            assert dialog._btn_ok.instate(["disabled"])
            dialog._confirmar()
            assert dialog.winfo_exists() == 1
            assert dialog.resultado is None
        finally:
            root.destroy()

    @needs_display
    def test_confirmar_entrega_selecao_e_fecha(self):
        root = tk.Tk()
        try:
            recebidas: list[SelecaoAtualizarTudo] = []
            dialog = AtualizarTudoDialog(
                root,
                ia_disponivel=lambda: True,
                on_confirm=recebidas.append,
            )
            dialog._vars["noticias"].set(False)
            dialog._vars["resumos"].set(True)
            dialog._btn_ok.invoke()
            assert recebidas == [
                SelecaoAtualizarTudo(
                    documentos=True,
                    noticias=False,
                    resumos=True,
                    mapas_mentais=False,
                )
            ]
            assert dialog.resultado == recebidas[0]
            assert dialog.winfo_exists() == 0
        finally:
            root.destroy()

    @needs_display
    def test_cancelar_fecha_sem_executar(self):
        root = tk.Tk()
        try:
            chamadas: list = []
            dialog = AtualizarTudoDialog(
                root,
                ia_disponivel=lambda: True,
                on_confirm=chamadas.append,
            )
            dialog._btn_cancel.invoke()
            assert chamadas == []
            assert dialog.resultado is None
            assert dialog.winfo_exists() == 0
        finally:
            root.destroy()
