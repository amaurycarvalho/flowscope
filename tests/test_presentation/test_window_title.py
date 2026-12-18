"""Testes do título dinâmico da janela com o nome do watchlist (headless).

A composição do título e os handlers de estado são exercitados sem ``Tk``:
a lógica pura vive em ``compor_titulo``/``arquivo_watchlist_inicial`` e os
handlers são mixados num host que apenas registra o título aplicado.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from flowscope.presentation.gui import app as app_mod
from flowscope.presentation.gui.app import (
    WatchlistTitleMixin,
    arquivo_watchlist_inicial,
    compor_titulo,
    nome_exibicao_watchlist,
)
from flowscope.presentation.gui.app_constants import TITLE_PREFIX


class _HostTitulo(WatchlistTitleMixin):
    """Host headless que registra o título aplicado, sem Tk."""

    def __init__(self, prefs: dict | None = None) -> None:
        self._prefs = {} if prefs is None else prefs
        self._watchlist_file: Path | None = None
        self._watchlist_dirty = False
        self._index_name: str | None = None
        self._controller = MagicMock()
        self._titulo = ""

    def title(self, texto: str | None = None) -> str:
        if texto is not None:
            self._titulo = texto
        return self._titulo


@pytest.fixture
def salvas(monkeypatch):
    """Captura as preferências gravadas, sem tocar no config real."""
    capturado: dict = {}
    monkeypatch.setattr(app_mod, "save_preferences", capturado.update)
    return capturado


class TestComporTitulo:
    def test_sem_arquivo_exibe_nova_lista(self):
        assert compor_titulo(None, None, False) == f"{TITLE_PREFIX} — Nova lista.txt"

    def test_arquivo_exibe_basename_sem_asterisco(self):
        titulo = compor_titulo(Path("/home/user/dados/petr4.txt"), None, False)
        assert titulo == f"{TITLE_PREFIX} — petr4.txt"

    def test_dirty_exibe_asterisco(self):
        titulo = compor_titulo(Path("/home/user/dados/petr4.txt"), None, True)
        assert titulo == f"{TITLE_PREFIX} — petr4.txt*"

    def test_indice_exibe_nome_do_indice(self):
        assert compor_titulo(None, "IBOV.txt", False) == f"{TITLE_PREFIX} — IBOV.txt"


class TestArquivoInicial:
    def test_caminho_guardado_vira_path(self):
        assert arquivo_watchlist_inicial("/home/user/dados/petr4.txt") == Path(
            "/home/user/dados/petr4.txt"
        )

    def test_ausente_ou_invalido_vira_none(self):
        assert arquivo_watchlist_inicial(None) is None
        assert arquivo_watchlist_inicial("") is None
        assert arquivo_watchlist_inicial(42) is None


class TestHandlersTitulo:
    def test_carregar_arquivo_atualiza_titulo_e_limpa_dirty(self, salvas):
        host = _HostTitulo()
        host._watchlist_dirty = True

        host._on_watchlist_file_changed(Path("/home/user/dados/petr4.txt"))

        assert host._titulo == f"{TITLE_PREFIX} — petr4.txt"
        assert host._watchlist_dirty is False
        assert host._prefs["last_ticker_file"] == "/home/user/dados/petr4.txt"
        assert salvas["last_ticker_file"] == "/home/user/dados/petr4.txt"

    def test_editar_conteudo_marca_dirty_e_asterisco(self, salvas):
        host = _HostTitulo()
        host._on_watchlist_file_changed(Path("/home/user/dados/petr4.txt"))

        host._on_watchlist_content_changed()

        assert host._watchlist_dirty is True
        assert host._titulo == f"{TITLE_PREFIX} — petr4.txt*"

    def test_indice_exibe_nome_do_indice(self, salvas):
        host = _HostTitulo()
        host._on_watchlist_file_changed(Path("/home/user/dados/petr4.txt"))

        host._on_index_click("IBOV")

        assert host._titulo == f"{TITLE_PREFIX} — IBOV.txt"
        assert host._watchlist_dirty is False
        host._controller.on_index_clicked.assert_called_once_with("IBOV")

    def test_indice_nao_sobrescreve_caminho_guardado(self, salvas):
        host = _HostTitulo()
        host._on_watchlist_file_changed(Path("/home/user/dados/petr4.txt"))
        salvas.clear()

        host._on_index_click("IBOV")

        assert "last_ticker_file" not in salvas
        assert host._prefs["last_ticker_file"] == "/home/user/dados/petr4.txt"

    def test_restauracao_no_startup_usa_basename(self):
        arquivo = arquivo_watchlist_inicial("/home/user/dados/petr4.txt")
        assert compor_titulo(arquivo, None, False) == f"{TITLE_PREFIX} — petr4.txt"


class TestNomeExibicaoWatchlist:
    def test_arquivo_usa_nome_base(self):
        host = _HostTitulo()
        host._watchlist_file = Path("/home/user/dados/petr4.txt")
        assert host._watchlist_display_name() == "petr4.txt"

    def test_indice_usa_nome_do_indice(self):
        host = _HostTitulo()
        host._index_name = "IBOV.txt"
        assert host._watchlist_display_name() == "IBOV.txt"

    def test_sem_arquivo_usa_nova_lista(self):
        host = _HostTitulo()
        assert host._watchlist_display_name() == "Nova lista.txt"
        assert nome_exibicao_watchlist(None, None) == "Nova lista.txt"


class _FakeListaWatchlist:
    def __init__(self, pendente: bool = False) -> None:
        self.pendente = pendente
        self.iniciadas = 0

    def tem_edicao_pendente(self) -> bool:
        return self.pendente

    def iniciar_nova_lista(self) -> None:
        self.iniciadas += 1


class TestNovaWatchlist:
    def _host(self, *, dirty: bool, pendente: bool = False) -> tuple:
        host = _HostTitulo(prefs={"last_ticker_file": "/home/user/dados/petr4.txt"})
        host._watchlist_file = Path("/home/user/dados/petr4.txt")
        host._watchlist_dirty = dirty
        lista = _FakeListaWatchlist(pendente)
        host._ticker_list = lista
        host._update_window_title()
        return host, lista

    def test_novo_sem_alteracoes_limpa_estado_e_titulo(self, salvas):
        host, lista = self._host(dirty=False)

        host._on_new_watchlist()

        assert lista.iniciadas == 1
        assert host._watchlist_file is None
        assert host._index_name is None
        assert host._watchlist_dirty is False
        assert host._prefs["last_ticker_file"] is None
        assert salvas["last_ticker_file"] is None
        assert host._titulo == f"{TITLE_PREFIX} — Nova lista.txt"

    def test_novo_com_alteracoes_cancelado_nao_altera_estado(
        self, monkeypatch, salvas
    ):
        host, lista = self._host(dirty=True)
        host._on_watchlist_content_changed()
        chamadas = []

        def _fake_ask(*args, **kwargs):
            chamadas.append((args, kwargs))
            return False

        monkeypatch.setattr(app_mod.messagebox, "askyesno", _fake_ask)

        host._on_new_watchlist()

        assert len(chamadas) == 1
        assert chamadas[0][1]["parent"] is host
        assert lista.iniciadas == 0
        assert host._watchlist_file == Path("/home/user/dados/petr4.txt")
        assert host._watchlist_dirty is True
        assert host._prefs["last_ticker_file"] == "/home/user/dados/petr4.txt"
        assert salvas == {}
        assert host._titulo == f"{TITLE_PREFIX} — petr4.txt*"

    def test_novo_com_alteracoes_confirmado_descarta_e_cria_lista(
        self, monkeypatch, salvas
    ):
        host, lista = self._host(dirty=True)
        monkeypatch.setattr(
            app_mod.messagebox,
            "askyesno",
            lambda *args, **kwargs: True,
        )

        host._on_new_watchlist()

        assert lista.iniciadas == 1
        assert host._watchlist_file is None
        assert host._watchlist_dirty is False
        assert host._prefs["last_ticker_file"] is None
        assert salvas["last_ticker_file"] is None
        assert host._titulo == f"{TITLE_PREFIX} — Nova lista.txt"

    def test_edicao_em_andamento_aciona_confirmacao(self, monkeypatch, salvas):
        host, lista = self._host(dirty=False, pendente=True)
        chamadas = []

        def _fake_ask(*args, **kwargs):
            chamadas.append(True)
            return False

        monkeypatch.setattr(app_mod.messagebox, "askyesno", _fake_ask)

        host._on_new_watchlist()

        assert chamadas == [True]
        assert lista.iniciadas == 0
        assert host._watchlist_file == Path("/home/user/dados/petr4.txt")
        assert salvas == {}
