import os
import tkinter as tk
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from flowscope.presentation.gui.widgets import ticker_list as ticker_list_mod
from flowscope.presentation.gui.widgets.ticker_list import TickerList
from flowscope.presentation.gui.widgets.ticker_list_utils import normalize_tickers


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

    def test_salvar_sugere_nome_atual_no_dialogo(self, monkeypatch):
        nomes = ["petr4.txt", "IBOV.txt", "Nova lista.txt"]
        capturados: list[dict] = []

        def _fake_save(**kwargs):
            capturados.append(kwargs)
            return ""

        monkeypatch.setattr(
            ticker_list_mod.filedialog, "asksaveasfilename", _fake_save
        )
        root = tk.Tk()
        try:
            atual = [nomes[0]]
            ticker_list = TickerList(
                root,
                initialdir="/home/user/dados",
                current_file_name=lambda: atual[0],
            )
            for nome in nomes:
                atual[0] = nome
                ticker_list._save()

            assert [item.get("initialfile") for item in capturados] == nomes
            assert all(
                item["initialdir"] == "/home/user/dados"
                and item["defaultextension"] == ".txt"
                for item in capturados
            )
        finally:
            root.destroy()

    def test_iniciar_nova_lista_limpa_entra_edicao_e_foca(self, monkeypatch):
        root = tk.Tk()
        try:
            ticker_list = TickerList(root)
            ticker_list.set_tickers(["PETR4", "VALE3"])
            foco = MagicMock()
            monkeypatch.setattr(ticker_list._text, "focus_set", foco)

            ticker_list.iniciar_nova_lista()

            assert ticker_list._view_mode is False
            assert ticker_list._edit_toggle_var.get() == 1
            assert ticker_list.get_tickers() == []
            assert ticker_list._view_tickers_snapshot == []
            assert ticker_list._text.index(tk.INSERT) == "1.0"
            assert ticker_list._text.winfo_manager() == "pack"
            foco.assert_called_once()
        finally:
            root.destroy()

    def test_transicao_de_modo_notifica_editar_e_novo(self):
        root = tk.Tk()
        try:
            eventos: list[bool] = []
            ticker_list = TickerList(
                root, on_edit_mode_changed=eventos.append
            )
            ticker_list.set_tickers(["PETR4"])
            assert eventos == []

            ticker_list._edit_toggle_var.set(1)
            ticker_list._on_mode_toggle()
            ticker_list._edit_toggle_var.set(0)
            ticker_list._on_mode_toggle()
            ticker_list.iniciar_nova_lista()

            assert eventos == [True, False, True]
        finally:
            root.destroy()

    def test_sair_da_edicao_notifica_antes_de_on_data_needed(self):
        root = tk.Tk()
        try:
            eventos: list[tuple] = []
            ticker_list = TickerList(root)
            ticker_list.rebind(
                on_edit_mode_changed=lambda ativo: eventos.append(("modo", ativo)),
                on_data_needed=lambda: eventos.append(
                    ("dados", ticker_list.em_modo_edicao())
                ),
            )
            ticker_list.set_tickers(["PETR4"])
            ticker_list._edit_toggle_var.set(1)
            ticker_list._on_mode_toggle()
            ticker_list._text.delete("1.0", tk.END)
            ticker_list._text.insert("1.0", "VALE3")
            ticker_list._edit_toggle_var.set(0)
            ticker_list._on_mode_toggle()

            assert eventos == [
                ("modo", True),
                ("modo", False),
                ("dados", False),
            ]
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

    def test_acao_e_precedida_pelo_separador_de_acoes(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._btn_filter) < ordem.index(
                ticker_list._action_sep
            )
            assert ordem.index(ticker_list._action_sep) < ordem.index(btn)
            assert ordem.index(btn) < ordem.index(ticker_list._sep)
        finally:
            root.destroy()

    def test_ocultar_e_reexibir_acao_preserva_ordem_do_grupo(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            fundamentos = self._add(ticker_list)
            documentos = ticker_list.add_action_button(
                lambda: None,
                icon="insert-object.png",
                tooltip="Atualizar todos os documentos",
            )
            ticker_list.set_action_button_visible(fundamentos, False)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._action_sep) < ordem.index(documentos)
            assert ordem.index(documentos) < ordem.index(ticker_list._sep)

            ticker_list.set_action_button_visible(fundamentos, True)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._action_sep) < ordem.index(fundamentos)
            assert ordem.index(fundamentos) < ordem.index(documentos)
            assert ordem.index(documentos) < ordem.index(ticker_list._sep)
        finally:
            root.destroy()

    def test_incluido_em_all_buttons(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            outro = ticker_list.add_action_button(
                lambda: None,
                icon="insert-object.png",
                tooltip="Atualizar todos os documentos",
            )
            assert btn in ticker_list.all_buttons()
            assert outro in ticker_list.all_buttons()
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

    def test_botao_novo_posicao_icone_tooltip_e_all_buttons(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            ordem = self._ordem(ticker_list)
            assert ordem.index(ticker_list._btn_new) < ordem.index(
                ticker_list._btn_load
            )
            assert ticker_list._btn_new.cget("image")
            assert ticker_list._btn_new.bind("<Enter>")
            assert ticker_list._btn_new in ticker_list.all_buttons()
        finally:
            root.destroy()

    def test_botao_novo_aciona_callback(self):
        root = tk.Tk()
        try:
            chamadas: list[bool] = []
            ticker_list = TickerList(root, on_new=lambda: chamadas.append(True))
            ticker_list._btn_new.invoke()
            assert chamadas == [True]
        finally:
            root.destroy()

    def test_edit_lock_buttons_exclui_toggle_de_edicao(self):
        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            docs = ticker_list.add_action_button(
                lambda: None,
                icon="insert-object.png",
                tooltip="Atualizar todos os documentos",
            )

            bloqueados = ticker_list.edit_lock_buttons()

            assert ticker_list._edit_toggle not in bloqueados
            assert ticker_list._btn_new in bloqueados
            assert ticker_list._btn_load in bloqueados
            assert ticker_list._btn_save in bloqueados
            assert ticker_list._btn_filter in bloqueados
            assert btn in bloqueados
            assert docs in bloqueados
        finally:
            root.destroy()

    def test_filtro_e_bloqueado_e_restaurado_com_demais_botoes(self):
        from flowscope.presentation.gui.app_status import StatusMixin

        root = tk.Tk()
        try:
            ticker_list = self._ticker_list(root)
            btn = self._add(ticker_list)
            docs = ticker_list.add_action_button(
                lambda: None,
                icon="insert-object.png",
                tooltip="Atualizar todos os documentos",
            )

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
            assert str(ticker_list._btn_new.cget("state")) == str(tk.DISABLED)
            assert str(btn.cget("state")) == str(tk.DISABLED)
            assert str(docs.cget("state")) == str(tk.DISABLED)
            host.restore_all_buttons()
            assert str(ticker_list._btn_filter.cget("state")) == str(tk.NORMAL)
            assert str(ticker_list._btn_new.cget("state")) == str(tk.NORMAL)
            assert str(btn.cget("state")) == str(tk.NORMAL)
            assert str(docs.cget("state")) == str(tk.NORMAL)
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


class TestEdicaoPendenteHeadless:
    def _lista(self, atuais: list[str], snapshot: list[str], view_mode: bool = False):
        lista = TickerList.__new__(TickerList)
        lista._view_mode = view_mode
        lista._view_tickers_snapshot = list(snapshot)
        lista._get_text_tickers = lambda: list(atuais)
        lista.get_all_listbox_tickers = lambda: list(atuais)
        return lista

    def test_texto_normalizado_igual_nao_marca_pendencia(self):
        atuais = normalize_tickers(" petr4 \n\n VALE3 ")
        lista = self._lista(atuais, ["PETR4", "VALE3"])
        assert lista.tem_edicao_pendente() is False

    def test_texto_diferente_marca_pendencia(self):
        lista = self._lista(["PETR4", "VALE3"], ["PETR4"])
        assert lista.tem_edicao_pendente() is True

    def test_modo_visualizacao_compara_listbox_com_snapshot(self):
        lista = self._lista(["PETR4"], ["PETR4"], view_mode=True)
        assert lista.tem_edicao_pendente() is False
        lista = self._lista(["VALE3"], ["PETR4"], view_mode=True)
        assert lista.tem_edicao_pendente() is True


class TestModoEdicaoHeadless:
    def _lista(self, eventos: list[bool]) -> TickerList:
        lista = TickerList.__new__(TickerList)
        lista._callbacks = {"on_edit_mode_changed": eventos.append}
        lista._view_mode = True
        lista._text = MagicMock()
        lista._text_scrollbar = MagicMock()
        lista._listbox = MagicMock()
        lista._listbox_scrollbar = MagicMock()
        lista._edit_toggle_var = MagicMock()
        lista._repack_action_buttons = MagicMock()
        lista._view_tickers_snapshot = ["PETR4"]
        return lista

    def test_toggle_notifica_entrada_e_saida(self):
        eventos: list[bool] = []
        lista = self._lista(eventos)
        lista._save_snapshot = MagicMock()
        lista._restore_from_snapshot_edit = MagicMock()

        lista._edit_toggle_var.get.return_value = 1
        lista._on_mode_toggle()
        lista._edit_toggle_var.get.return_value = 0
        lista._on_mode_toggle()

        assert eventos == [True, False]

    def test_iniciar_nova_lista_notifica_entrada(self):
        eventos: list[bool] = []
        lista = self._lista(eventos)

        lista.iniciar_nova_lista()

        assert eventos == [True]
        assert lista._view_mode is False
        assert lista._view_tickers_snapshot == []
