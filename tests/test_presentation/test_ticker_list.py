import os
import tkinter as tk
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from flowscope.presentation.gui.widgets import ticker_list as ticker_list_mod
from flowscope.presentation.gui.widgets.ticker_list import TickerList


needs_display = pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="Test requires a display (no DISPLAY env var)",
)


@needs_display
class TestCallbacks:
    def test_set_tickers_nao_dispara_on_change(self):
        root = tk.Tk()
        try:
            on_change = MagicMock()
            ticker_list = TickerList(root, on_change=on_change)

            ticker_list.set_tickers(["PETR4", "VALE3"])

            on_change.assert_not_called()
        finally:
            root.destroy()

    def test_selecao_manual_nao_dispara_on_change(self):
        root = tk.Tk()
        try:
            on_change = MagicMock()
            ticker_list = TickerList(root, on_change=on_change)
            ticker_list.set_tickers(["PETR4", "VALE3"])
            ticker_list._listbox.selection_clear(0, tk.END)
            ticker_list._listbox.selection_set(0)

            ticker_list._on_listbox_select()

            on_change.assert_not_called()
        finally:
            root.destroy()

    def test_get_tickers_retorna_watchlist_completa_sem_filtro_por_selecao(self):
        root = tk.Tk()
        try:
            ticker_list = TickerList(root)
            ticker_list.set_tickers(["PETR4", "VALE3"])
            ticker_list._listbox.selection_clear(0, tk.END)
            ticker_list._listbox.selection_set(0)

            assert ticker_list.get_tickers() == ["PETR4", "VALE3"]
        finally:
            root.destroy()

    def test_salvar_no_modo_visualizacao_grava_watchlist_completa(
        self, monkeypatch, tmp_path
    ):
        arquivo = tmp_path / "carteira.txt"
        monkeypatch.setattr(
            ticker_list_mod.filedialog, "asksaveasfilename", lambda **k: str(arquivo)
        )
        root = tk.Tk()
        try:
            ticker_list = TickerList(root)
            ticker_list.set_tickers(["PETR4", "VALE3"])
            ticker_list._listbox.selection_clear(0, tk.END)
            ticker_list._listbox.selection_set(0)

            ticker_list._save()

            assert arquivo.read_text(encoding="utf-8") == "PETR4\nVALE3"
        finally:
            root.destroy()

    def test_load_dispara_com_caminho_completo(self, monkeypatch, tmp_path):
        arquivo = tmp_path / "petr4.txt"
        arquivo.write_text("PETR4\nVALE3", encoding="utf-8")
        monkeypatch.setattr(
            ticker_list_mod.filedialog, "askopenfilename", lambda **k: str(arquivo)
        )
        root = tk.Tk()
        try:
            recebidos: list[Path] = []
            ticker_list = TickerList(root, on_file_changed=recebidos.append)

            ticker_list._load()

            assert recebidos == [arquivo]
        finally:
            root.destroy()

    def test_save_dispara_com_caminho_completo(self, monkeypatch, tmp_path):
        arquivo = tmp_path / "carteira.txt"
        monkeypatch.setattr(
            ticker_list_mod.filedialog, "asksaveasfilename", lambda **k: str(arquivo)
        )
        root = tk.Tk()
        try:
            recebidos: list[Path] = []
            ticker_list = TickerList(root, on_file_changed=recebidos.append)
            ticker_list.set_tickers(["PETR4"])

            ticker_list._save()

            assert recebidos == [arquivo]
            assert arquivo.read_text(encoding="utf-8") == "PETR4"
        finally:
            root.destroy()

    def test_editar_conteudo_dispara(self):
        root = tk.Tk()
        try:
            on_content_changed = MagicMock()
            ticker_list = TickerList(root, on_content_changed=on_content_changed)
            ticker_list.set_tickers(["PETR4"])

            ticker_list._save_snapshot()
            ticker_list._text.delete("1.0", tk.END)
            ticker_list._text.insert("1.0", "PETR4\nVALE3")
            ticker_list._restore_from_snapshot_edit()

            on_content_changed.assert_called_once()
        finally:
            root.destroy()

    def test_editar_conteudo_dispara_recarga_por_data_needed(self):
        root = tk.Tk()
        try:
            on_data_needed = MagicMock()
            ticker_list = TickerList(root, on_data_needed=on_data_needed)
            ticker_list.set_tickers(["PETR4"])

            ticker_list._save_snapshot()
            ticker_list._text.delete("1.0", tk.END)
            ticker_list._text.insert("1.0", "PETR4\nVALE3")
            ticker_list._restore_from_snapshot_edit()

            on_data_needed.assert_called_once()
        finally:
            root.destroy()

    def test_selecao_nao_dispara(self):
        root = tk.Tk()
        try:
            on_content_changed = MagicMock()
            ticker_list = TickerList(root, on_content_changed=on_content_changed)
            ticker_list.set_tickers(["PETR4", "VALE3"])

            ticker_list._on_listbox_select()

            on_content_changed.assert_not_called()
        finally:
            root.destroy()

    def test_conteudo_inalterado_nao_dispara(self):
        root = tk.Tk()
        try:
            on_content_changed = MagicMock()
            ticker_list = TickerList(root, on_content_changed=on_content_changed)
            ticker_list.set_tickers(["PETR4", "VALE3"])

            ticker_list._save_snapshot()
            ticker_list._restore_from_snapshot_edit()

            on_content_changed.assert_not_called()
        finally:
            root.destroy()


@needs_display
class TestActionButton:
    def _ticker_list(self, root) -> TickerList:
        return TickerList(
            root,
            on_index_click={
                "IBOV": lambda: None,
                "IDIV": lambda: None,
                "IFIX": lambda: None,
            },
        )

    def _add(self, ticker_list) -> tk.Button:
        return ticker_list.add_action_button(
            lambda: None,
            icon="edit-redo.png",
            tooltip="Atualizar fundamentos",
        )

    def _ordem(self, ticker_list) -> list:
        return ticker_list._btn_frame.pack_slaves()

    def test_adicionado_apos_filtrar_fundamentos(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._btn_filter) < ordem.index(btn)
            assert ordem.index(btn) < ordem.index(ticker_list._sep)
        finally:
            root.destroy()

    def test_incluido_em_all_buttons(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            assert btn in ticker_list.all_buttons()
        finally:
            root.destroy()

    def test_usa_icone_e_tooltip(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            assert btn.cget("image")
            assert btn.cget("text") == ""
            assert btn.bind("<Enter>")
        finally:
            root.destroy()

    def test_visibilidade(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            ticker_list.set_action_button_visible(btn, False)
            assert btn.winfo_manager() == ""
            ticker_list.set_action_button_visible(btn, True)
            assert btn.winfo_manager() == "pack"
        finally:
            root.destroy()

    def test_rebuild_de_indices_mantem_acao_no_grupo(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            ticker_list.rebind(
                on_index_click={
                    "IBOV": lambda: None,
                    "IDIV": lambda: None,
                    "IFIX": lambda: None,
                }
            )
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._btn_filter) < ordem.index(btn)
            assert ordem.index(btn) < ordem.index(ticker_list._sep)
        finally:
            root.destroy()

    def test_botao_filtrar_fundamentos_visivel_com_icone_tooltip_e_ordem(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._edit_toggle) < ordem.index(
                ticker_list._btn_filter
            )
            assert ordem.index(ticker_list._btn_filter) < ordem.index(
                ticker_list._sep
            )
            assert ticker_list._btn_filter.cget("image")
            assert ticker_list._btn_filter.bind("<Enter>")
            assert ticker_list._btn_filter in ticker_list.all_buttons()

            ticker_list._edit_toggle_var.set(1)
            ticker_list._on_mode_toggle()
            assert ticker_list._btn_filter.winfo_manager() == "pack"
        finally:
            root.destroy()

    def test_botao_filtrar_fundamentos_aciona_callback(self):
        root = tk.Tk()
        try:
            chamadas: list[bool] = []
            ticker_list = TickerList(
                root, on_filter_fundamentos=lambda: chamadas.append(True)
            )
            ticker_list._btn_filter.invoke()
            assert chamadas == [True]
        finally:
            root.destroy()

    def test_botao_filtrar_fundamentos_alterna_icones_conforme_estado(self):
        root = tk.Tk()
        try:
            ticker_list = TickerList(root)
            carregados: list[str] = []

            def _fake_load(nome: str, size: tuple = (20, 20)):
                carregados.append(nome)
                return ticker_list._btn_filter.cget("image")

            ticker_list._load_icon = _fake_load
            ticker_list.set_filter_active(True)
            assert carregados[-1] == "filter.png"
            ticker_list.set_filter_active(False)
            assert carregados[-1] == "filter-clear.png"
            ticker_list.set_filter_active(False)
            assert carregados[-1] == "filter-clear.png"
            assert ticker_list._btn_filter.cget("image")
        finally:
            root.destroy()

    def test_botao_filtrar_fundamentos_inicia_com_icone_sem_filtro(self):
        root = tk.Tk()
        try:
            carregados: list[str] = []
            original = TickerList._load_icon

            def _fake_load(self, nome: str, size: tuple = (20, 20)):
                carregados.append(nome)
                return original(self, nome, size)

            TickerList._load_icon = _fake_load
            try:
                TickerList(root)
            finally:
                TickerList._load_icon = original
            assert "filter-clear.png" in carregados
            assert "filter.png" not in carregados
        finally:
            root.destroy()

    def test_filtro_e_bloqueado_e_restaurado_com_demais_botoes(self):
        from flowscope.presentation.gui.app_status import StatusMixin

        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)

            class _Host(StatusMixin):
                def __init__(self) -> None:
                    self._flash_after_id = None
                    self._load_button = MagicMock()
                    self._today_button = MagicMock()
                    self._shortcut_btn = None
                    self._copy_data_btn = MagicMock()
                    self._ticker_list = ticker_list
                    self._period_combo = MagicMock()
                    self._sampling_combo = MagicMock()
                    self._date_entry = MagicMock()

            host = _Host()
            host.disable_all_buttons()
            assert str(ticker_list._btn_filter.cget("state")) == str(
                tk.DISABLED
            )
            host.restore_all_buttons()
            assert str(ticker_list._btn_filter.cget("state")) == str(tk.NORMAL)
        finally:
            root.destroy()

    def test_botoes_de_indice_tem_tooltip(self):
        from flowscope.presentation.gui.widgets.ticker_list import _TOOLTIPS_INDICE

        assert _TOOLTIPS_INDICE == {
            "IBOV": "principais ações negociadas na B3",
            "IDIV": "ações com os maiores dividendos da B3",
            "IFIX": "principais fundos imobiliários (FIIs)",
        }

        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            por_texto = {btn.cget("text"): btn for btn in ticker_list._index_buttons}
            for label in ("IBOV", "IDIV", "IFIX"):
                assert por_texto[label].bind("<Enter>")
        finally:
            root.destroy()
