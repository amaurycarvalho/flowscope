"""Testes headless das ações em background do mapa mental."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.presentation.gui.app_mapa_mental_actions import (
    MapaMentalActionsMixin,
)
from flowscope.presentation.gui.background.events import (
    Outcome,
    Progresso,
    Termino,
)
from flowscope.presentation.gui.mapa_mental_job import GRUPO, POLITICA


class _BackgroundFake:
    def __init__(self, ativos: set[str] | None = None) -> None:
        self.ativos = set(ativos or ())
        self.chamadas: list[tuple] = []

    def tem_ativo(self, grupo: str) -> bool:
        return grupo in self.ativos

    def submit(self, trabalho, **kwargs):
        self.chamadas.append((trabalho, kwargs))


class _PainelFake:
    def __init__(self) -> None:
        self.atualizando: list[bool] = []
        self.carregados: list[str] = []
        self.habilitado = True
        self.copy = MagicMock()

    def atualizar_habilitado(self) -> bool:
        return self.habilitado and not (self.atualizando and self.atualizando[-1])

    def definir_atualizando(self, valor: bool) -> None:
        self.atualizando.append(valor)

    def carregar(self, ticker: str) -> None:
        self.carregados.append(ticker)


class _Host(MapaMentalActionsMixin):
    def __init__(self, *, background=None, ticker="PETR4") -> None:
        self._mapa_mental_panel = _PainelFake()
        self._mapa_mental_adapters = SimpleNamespace(atualizar=object())
        self._background = background
        self._ticker_selecionado = ticker
        self._presenter = MagicMock()
        self._fallback_clipboard_text = MagicMock()
        self.statuses: list[tuple[str, str]] = []

    def _set_status(self, msg, icone=""):
        self.statuses.append((msg, icone))

    def _flash_status(self, msg, icone=""):
        self.statuses.append((msg, icone))

    def _ticker_apresentado(self):
        return self._ticker_selecionado


class _CtxFake:
    def __init__(self) -> None:
        self.token = None
        self.progressos: list[dict] = []

    def progress(self, **kwargs) -> None:
        self.progressos.append(kwargs)


def _resultado(status: StatusMapa, detalhe: str = "") -> ResultadoMapa:
    return ResultadoMapa("PETR4", status, detalhe=detalhe)


def test_submete_job_com_grupo_politica_e_guarda(monkeypatch) -> None:
    monkeypatch.setattr(
        "flowscope.presentation.composicao.bloqueio_de_escrita",
        lambda: __import__("contextlib").nullcontext(),
    )
    chamadas = []

    def executar(ctx, caso, ticker):
        chamadas.append(ticker)
        return _resultado(StatusMapa.ATUALIZADO)

    monkeypatch.setattr(
        "flowscope.presentation.gui.app_mapa_mental_actions."
        "executar_atualizacao_mapa",
        executar,
    )
    host = _Host(background=_BackgroundFake())
    host._atualizar_mapa_mental()
    assert host._mapa_mental_panel.atualizando == [True]
    trabalho, opcoes = host._background.chamadas[0]
    assert opcoes["grupo"] == GRUPO
    assert opcoes["politica"] == POLITICA
    assert opcoes["cancelavel"] is True
    trabalho(_CtxFake())
    assert chamadas == ["PETR4"]
    opcoes["ao_termino"](Termino(outcome=Outcome.SUCESSO))
    assert host._mapa_mental_panel.carregados == ["PETR4"]
    assert host._mapa_mental_panel.atualizando[-1] is False
    assert host.statuses[-1] == ("Mapa mental atualizado!", "✓")


def test_nao_submete_sem_ia_ou_com_job_ativo() -> None:
    host = _Host(background=_BackgroundFake(ativos={GRUPO}))
    host._atualizar_mapa_mental()
    assert host._background.chamadas == []
    host = _Host(background=_BackgroundFake())
    host._mapa_mental_panel.habilitado = False
    host._atualizar_mapa_mental()
    assert host._background.chamadas == []


def test_resultados_nao_atualizados_mantem_cache_e_informam() -> None:
    host = _Host()
    for status, detalhe, esperado in (
        (StatusMapa.JA_ATUALIZADO, "", "Mapa mental já está atualizado."),
        (StatusMapa.SEM_FONTES, "", "Sem documentos ou notícias relevantes em cache para o mapa mental."),
        (StatusMapa.CANCELADO, "", "Atualização do mapa mental interrompida."),
        (StatusMapa.SEM_IA, "", "Configure a I.A. para atualizar o mapa mental."),
        (StatusMapa.FALHA, "Cota da IA esgotada", "Cota da I.A. esgotada ao atualizar o mapa mental."),
        (StatusMapa.FALHA, "erro", "Falha ao atualizar o mapa mental."),
    ):
        host.statuses.clear()
        host._finalizar_mapa_mental(
            Termino(outcome=Outcome.SUCESSO), "PETR4", 0, _resultado(status, detalhe)
        )
        assert host.statuses[-1][0] == esperado
    assert host._mapa_mental_panel.carregados == []


def test_resultado_obsoleto_e_descartado() -> None:
    host = _Host()
    host._mapa_mental_geracao = 2
    host._ticker_selecionado = "VALE3"
    host._finalizar_mapa_mental(
        Termino(outcome=Outcome.SUCESSO), "PETR4", 1, _resultado(StatusMapa.ATUALIZADO)
    )
    assert host._mapa_mental_panel.carregados == []
    assert host.statuses == []


def test_termino_sem_resultado_e_falha_restaura_botao() -> None:
    host = _Host()
    host._finalizar_mapa_mental(Termino(outcome=Outcome.FALHA), "PETR4", 0, None)
    assert host._mapa_mental_panel.atualizando[-1] is False
    assert host.statuses[-1] == ("Mapa mental não atualizado.", "⚠")


def test_progresso_usa_presenter() -> None:
    host = _Host()
    host._tratar_progresso_mapa_mental(
        Progresso(detalhe="Triagem de notícias", atual=0, total=1)
    )
    host._presenter.on_progress.assert_called_once_with(
        0, 1, "Triagem de notícias"
    )


def test_copia_mapa_com_pyxclip_e_fallback(monkeypatch) -> None:
    host = _Host()
    copiados: list[str] = []

    class _Pyxclip:
        @staticmethod
        def copy(texto: str) -> None:
            copiados.append(texto)

    monkeypatch.setitem(__import__("sys").modules, "pyxclip", _Pyxclip)
    host._copiar_mapa_mental("# Mapa")
    assert copiados == ["# Mapa"]
    assert host.statuses  # não falha sem _flash_status
    monkeypatch.setitem(__import__("sys").modules, "pyxclip", None)
    host._copiar_mapa_mental("# Mapa 2")
    host._fallback_clipboard_text.assert_called_once_with("# Mapa 2")


def test_copia_sem_texto_nao_faz_nada() -> None:
    host = _Host()
    host._copiar_mapa_mental("")
    host._fallback_clipboard_text.assert_not_called()


def test_execucao_sincrona_sem_background(monkeypatch) -> None:
    monkeypatch.setattr(
        "flowscope.presentation.gui.app_mapa_mental_actions."
        "executar_atualizacao_mapa",
        lambda ctx, caso, ticker: _resultado(StatusMapa.JA_ATUALIZADO),
    )
    host = _Host(background=None)
    host._atualizar_mapa_mental()
    assert host._mapa_mental_panel.atualizando == [True, False]
    assert host.statuses[-1][0] == "Mapa mental já está atualizado."


def test_job_propaga_progresso_numerico_do_caso_de_uso() -> None:
    from flowscope.presentation.gui.mapa_mental_job import (
        executar_atualizacao_mapa,
    )

    class _Caso:
        def atualizar(self, ticker, cancel_token=None, progress=None):
            progress("Investigando fontes", 42, 100)
            return _resultado(StatusMapa.ATUALIZADO)

    ctx = _CtxFake()
    executar_atualizacao_mapa(ctx, _Caso(), "PETR4")
    assert ctx.progressos[-1] == {
        "detalhe": "Investigando fontes",
        "atual": 42,
        "total": 100,
    }
