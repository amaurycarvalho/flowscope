"""Testes da ação de atualização em lote da watchlist na GUI."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

from flowscope.application.cancellation import CancellationToken
from flowscope.presentation.gui import documentos_watchlist_job as job
from flowscope.presentation.gui.app_actions import ActionsMixin
from flowscope.presentation.gui.app_documentos_actions import (
    DocumentosAquisicaoMixin,
)
from flowscope.presentation.gui.app_resumos_actions import ResumosActionsMixin
from flowscope.presentation.gui.app_tab_actions import TabActionsMixin
from flowscope.presentation.gui.app_wiring import WiringMixin
from flowscope.presentation.gui.background.events import (
    Outcome,
    Progresso,
    Termino,
)
from flowscope.presentation.gui import app_documentos_watchlist_actions
from flowscope.presentation.gui.documentos_watchlist_job import (
    GRUPO,
    POLITICA,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    ResultadoNoticiasWatchlist,
    ResultadoResumoNoticias,
    mensagem_lote_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    SelecaoAtualizarTudo,
)
from flowscope.presentation.gui.documentos_job import ResultadoAtualizacao


class _BackgroundFake:
    def __init__(self, ativos=()) -> None:
        self.ativos = set(ativos)
        self.chamadas: list[tuple] = []

    def tem_ativo(self, grupo: str) -> bool:
        return grupo in self.ativos

    def submit(self, trabalho, **kwargs):
        self.chamadas.append((trabalho, kwargs))


class _Host(ActionsMixin):
    def __init__(self, tickers=("PETR4", "VALE3")) -> None:
        self._ticker_list = SimpleNamespace(get_tickers=lambda: list(tickers))
        self._background = _BackgroundFake()
        self._date_entry = MagicMock()
        self._date_entry.get_date.return_value = date(2026, 12, 18)
        self._aquisicao_documentos = object()
        self._aquisicao_titulos = None
        self._deduplicar_documentos = MagicMock()
        self._aquisicao_noticias = object()
        self._deduplicar_noticias = MagicMock()
        self._documentos_adapters = None
        self._noticias_adapters = None
        self._renda_fixa_adapters = None
        self._presenter = MagicMock()
        self._documents_panel = MagicMock()
        self._ticker_selecionado = "PETR4"
        self.flashs: list[tuple[str, str]] = []
        self.agendados: list = []
        self.reloads: list = []
        self.noticias_reloads: list = []

    def _ticker_apresentado(self):
        return self._ticker_selecionado

    def after(self, _ms, callback):
        self.agendados.append(callback)
        return "id"

    def _flash_status(self, mensagem, icone=""):
        self.flashs.append((mensagem, icone))

    def _submeter_leitura_documentos(self, ticker):
        self.reloads.append(ticker)

    def _remontar_noticias(self):
        self.noticias_reloads.append(True)


class _CtxFake:
    def __init__(self) -> None:
        self.token = CancellationToken()
        self.progressos: list[dict] = []

    def progress(self, **kwargs) -> None:
        self.progressos.append(kwargs)


def _montar_dialogo_fake(
    monkeypatch,
    selecao: SelecaoAtualizarTudo | None = None,
    confirmar: bool = True,
):
    capturado: dict = {}

    class _DialogFake:
        def __init__(self, parent, *, ia_disponivel, on_confirm):
            capturado["parent"] = parent
            capturado["ia"] = ia_disponivel()
            capturado["on_confirm"] = on_confirm
            if confirmar:
                on_confirm(selecao or SelecaoAtualizarTudo())

    monkeypatch.setattr(
        app_documentos_watchlist_actions, "AtualizarTudoDialog", _DialogFake
    )
    return capturado


class TestAcaoAtualizarTodosDocumentos:
    def test_submete_job_com_watchlist_completa_e_data_de_referencia(self, monkeypatch):
        chamadas = []

        def executar(ctx, tickers, ref, **kwargs):
            chamadas.append((list(tickers), ref, kwargs))
            return ResultadoLoteDocumentos(
                atualizacoes={"PETR4": ResultadoAtualizacao()}
            )

        monkeypatch.setattr(
            "flowscope.presentation.gui.app_documentos_watchlist_actions."
            "executar_atualizacao_watchlist",
            executar,
        )
        host = _Host()
        selecao = SelecaoAtualizarTudo(documentos=True, noticias=False)
        _montar_dialogo_fake(monkeypatch, selecao)

        host._on_atualizar_todos_documentos()
        trabalho, opcoes = host._background.chamadas[0]
        trabalho(_CtxFake())

        assert len(chamadas) == 1
        tickers, ref, kwargs = chamadas[0]
        assert tickers == ["PETR4", "VALE3"]
        assert ref == date(2026, 12, 18)
        assert kwargs["aquisicao_documentos"] is host._aquisicao_documentos
        assert kwargs["deduplicar"] is host._deduplicar_documentos
        assert kwargs["resumo"] is None
        assert kwargs["selecao"] is selecao
        assert kwargs["aquisicao_noticias"] is host._aquisicao_noticias
        assert kwargs["deduplicar_noticias"] is host._deduplicar_noticias
        assert opcoes["grupo"] == GRUPO
        assert opcoes["politica"] == POLITICA
        assert opcoes["cancelavel"] is True
        assert opcoes["limite_inatividade_s"] == 600.0
        assert opcoes["ao_progresso"] == host._ao_progresso_lote_watchlist
        assert callable(opcoes["ao_termino"])
        assert callable(opcoes["ao_erro"])

    def test_watchlist_vazia_nao_abre_dialogo_nem_submete(self, monkeypatch):
        capturado = _montar_dialogo_fake(monkeypatch)
        host = _Host(tickers=())
        host._on_atualizar_todos_documentos()
        assert capturado == {}
        assert host._background.chamadas == []
        assert any("Watchlist vazia" in msg for msg, _ in host.flashs)

    def test_lote_ativo_nao_abre_dialogo_nem_submete(self, monkeypatch):
        capturado = _montar_dialogo_fake(monkeypatch)
        host = _Host()
        host._background = _BackgroundFake(ativos={GRUPO})
        host._on_atualizar_todos_documentos()
        assert capturado == {}
        assert host._background.chamadas == []
        assert any("em andamento" in msg for msg, _ in host.flashs)

    def test_aquisicao_indisponivel_nao_abre_dialogo(self, monkeypatch):
        capturado = _montar_dialogo_fake(monkeypatch)
        host = _Host()
        host._aquisicao_documentos = None
        host._on_atualizar_todos_documentos()
        assert capturado == {}
        assert host._background.chamadas == []
        assert any("indisponível" in msg for msg, _ in host.flashs)

    def test_erro_inesperado_reporta_motivo_na_barra_de_status(self):
        host = _Host()
        evento = SimpleNamespace(excecao=RuntimeError("sem rede"))
        host._ao_erro_lote_watchlist(evento)
        assert any(
            "Não foi possível concluir Atualizar tudo: sem rede" in msg
            for msg, _ in host.flashs
        )

    def test_cancelar_dialogo_nao_submete(self, monkeypatch):
        _montar_dialogo_fake(monkeypatch, confirmar=False)
        host = _Host()
        host._on_atualizar_todos_documentos()
        assert host._background.chamadas == []

    def test_dialogo_recebe_disponibilidade_de_ia(self, monkeypatch):
        host = _Host()
        host._documentos_adapters = SimpleNamespace(
            catalogo_use_case=MagicMock(),
            summary_service=SimpleNamespace(disponivel=lambda: True),
            text_store=MagicMock(),
            guidance_service=MagicMock(),
            llm_available=lambda: True,
        )
        capturado = _montar_dialogo_fake(monkeypatch, confirmar=False)
        host._on_atualizar_todos_documentos()
        assert capturado["ia"] is True
        assert capturado["parent"] is host

    def test_progresso_e_repassado_ao_apresentador(self):
        host = _Host()
        host._ao_progresso_lote_watchlist(
            Progresso(detalhe="Atualizando PETR4", atual=1, total=3)
        )
        host._presenter.on_progress.assert_called_once_with(
            1, 3, "Atualizando PETR4"
        )

    def test_conclusao_agenda_recarga_e_reporta_desfecho(self, monkeypatch):
        resultado = ResultadoLoteDocumentos(
            atualizacoes={"PETR4": ResultadoAtualizacao()}
        )
        monkeypatch.setattr(
            "flowscope.presentation.gui.app_documentos_watchlist_actions."
            "executar_atualizacao_watchlist",
            lambda ctx, tickers, ref, **kwargs: resultado,
        )
        host = _Host()
        _montar_dialogo_fake(monkeypatch)
        host._on_atualizar_todos_documentos()
        trabalho, opcoes = host._background.chamadas[0]
        trabalho(_CtxFake())
        opcoes["ao_termino"](Termino(outcome=Outcome.SUCESSO))

        assert len(host.agendados) == 1
        host.agendados[0]()
        assert host.reloads == ["PETR4"]
        host._documents_panel.refresh_resumir_button.assert_called_once_with()
        assert host.flashs == [
            mensagem_lote_documentos(resultado)
        ]

    def test_cancelamento_agenda_recarga_sem_mensagem_agregada(self):
        host = _Host()
        host._finalizar_lote_watchlist(
            Termino(outcome=Outcome.CANCELADO), ResultadoLoteDocumentos()
        )
        assert len(host.agendados) == 1
        assert host.flashs == []

    def test_recarga_usa_ticker_apresentado_no_momento_do_termino(self):
        host = _Host()
        host._finalizar_lote_watchlist(
            Termino(outcome=Outcome.SUCESSO), ResultadoLoteDocumentos()
        )
        host._ticker_selecionado = "VALE3"
        host.agendados[0]()
        assert host.reloads == ["VALE3"]

    def test_recursos_resumo_montam_fachada_com_inferencia(self):
        adaptadores = SimpleNamespace(
            catalogo_use_case=MagicMock(),
            summary_service=SimpleNamespace(disponivel=lambda: True),
            text_store=MagicMock(),
            guidance_service=MagicMock(),
            llm_available=lambda: True,
        )
        inferencia = object()
        host = _Host()
        host._documentos_adapters = adaptadores
        host._renda_fixa_adapters = SimpleNamespace(inferencia=inferencia)

        recursos = host._recursos_resumo_watchlist()

        assert recursos is not None
        assert recursos.disponivel() is True
        assert recursos.inferencia is inferencia
        assert callable(recursos.detectar_pendencias)


class TestGuardsIntegracaoLote:
    def test_resumos_em_andamento_considera_grupo_do_lote(self):
        class _HostResumo(ResumosActionsMixin):
            def __init__(self, background):
                self._background = background

        host = _HostResumo(_BackgroundFake(ativos={GRUPO}))
        assert host._resumos_em_andamento() is True

    def test_resumos_em_andamento_considera_grupo_resumos(self):
        class _HostResumo(ResumosActionsMixin):
            def __init__(self, background):
                self._background = background

        host = _HostResumo(_BackgroundFake(ativos={"resumos"}))
        assert host._resumos_em_andamento() is True

    def test_aquisicao_por_ticker_bloqueada_durante_lote(self):
        class _HostDocumentos(DocumentosAquisicaoMixin):
            def __init__(self) -> None:
                self._documents_panel = MagicMock()
                self._aquisicao_documentos = object()
                self._background = _BackgroundFake(ativos={GRUPO})

        host = _HostDocumentos()
        host._adquirir_documentos("PETR4")

        assert host._background.chamadas == []
        host._documents_panel.mostrar_carregando.assert_not_called()


class TestWiringAcoesWatchlist:
    def test_wiring_cria_icones_tooltips_e_botao_ao_lado(self):
        host = WiringMixin()
        host._ticker_list = MagicMock()
        host._on_atualizar_fundamentos = MagicMock()
        host._on_atualizar_todos_documentos = MagicMock()
        host._ticker_list.add_action_button.side_effect = [
            "btn_fundamentos",
            "btn_documentos",
        ]

        host._wire_watchlist_action_buttons()

        chamadas = host._ticker_list.add_action_button.call_args_list
        assert chamadas[0].args == (host._on_atualizar_fundamentos,)
        assert chamadas[0].kwargs == {
            "icon": "view-refresh-plus.png",
            "tooltip": "Atualizar fundamentos",
        }
        assert chamadas[1].args == (host._on_atualizar_todos_documentos,)
        assert chamadas[1].kwargs == {
            "icon": "insert-object.png",
            "tooltip": "Atualizar tudo",
        }
        host._ticker_list.set_action_button_visible.assert_called_once_with(
            "btn_fundamentos", False
        )
        assert host._watchlist_docs_refresh_btn == "btn_documentos"

    def test_visibilidade_de_fundamentos_nao_oculta_documentos(self):
        host = WiringMixin()
        host._ticker_list = MagicMock()
        host._on_atualizar_fundamentos = MagicMock()
        host._on_atualizar_todos_documentos = MagicMock()
        host._ticker_list.add_action_button.side_effect = [
            "btn_fundamentos",
            "btn_documentos",
        ]
        host._wire_watchlist_action_buttons()
        host._ticker_list.set_action_button_visible.reset_mock()

        TabActionsMixin._sync_fundamental_refresh_visibility(
            host, "Análise Geral", "VWAP"
        )
        TabActionsMixin._sync_fundamental_refresh_visibility(
            host, "Análise Geral", "Fundamentos"
        )

        chamadas = host._ticker_list.set_action_button_visible.call_args_list
        assert [c.args for c in chamadas] == [
            ("btn_fundamentos", False),
            ("btn_fundamentos", True),
        ]


class TestMapaMentalNoLoteWatchlist:
    def test_recursos_incluem_caso_de_uso_do_mapa(self):
        host = _Host()
        adaptadores = SimpleNamespace(
            catalogo_use_case=MagicMock(),
            summary_service=SimpleNamespace(disponivel=lambda: True),
            text_store=MagicMock(),
            guidance_service=MagicMock(),
            llm_available=lambda: True,
        )
        caso = object()
        host._documentos_adapters = adaptadores
        host._renda_fixa_adapters = SimpleNamespace(inferencia=None)
        host._mapa_mental_adapters = SimpleNamespace(atualizar=caso)

        recursos = host._recursos_resumo_watchlist()

        assert recursos is not None
        assert recursos.mapa is caso

    def test_recarga_final_do_lote_rele_o_mapa_mental(self):
        host = _Host()
        host._mapa_mental_panel = MagicMock()
        host._recarregar_painel_apos_lote_watchlist()
        host._mapa_mental_panel.recarregar.assert_called_once_with()

    def test_recarga_inclui_noticias_e_mapa_quando_executados(self):
        from flowscope.application.mapa_mental.modelos import (
            ResultadoMapa,
            StatusMapa,
        )

        host = _Host()
        host._mapa_mental_panel = MagicMock()
        resultado = ResultadoLoteDocumentos(
            noticias=ResultadoNoticiasWatchlist(adquiridos=2),
            resumo_noticias=ResultadoResumoNoticias(resumidos=1),
            mapas={"PETR4": ResultadoMapa("PETR4", StatusMapa.ATUALIZADO)},
        )
        host._recarregar_painel_apos_lote_watchlist(resultado)
        assert host.noticias_reloads == [True]
        host._mapa_mental_panel.recarregar.assert_called_once_with()

    def test_nao_recarrega_paineis_de_etapas_nao_executadas(self):
        host = _Host()
        host._mapa_mental_panel = MagicMock()
        resultado = ResultadoLoteDocumentos(
            atualizacoes={"PETR4": ResultadoAtualizacao()}
        )
        host._recarregar_painel_apos_lote_watchlist(resultado)
        assert host.noticias_reloads == []
        host._mapa_mental_panel.recarregar.assert_not_called()


class TestRecursosNoticiasWatchlist:
    def test_monta_fachada_e_detector_de_pendencias(self):
        from flowscope.presentation.noticias_lote import PainelNoticiasHeadless

        adaptadores = SimpleNamespace(
            catalogo_use_case=MagicMock(),
            summary_service=SimpleNamespace(disponivel=lambda: True),
            text_store=MagicMock(),
            baixar_vinculo=MagicMock(),
            llm_available=lambda: True,
        )
        host = _Host()
        host._noticias_adapters = adaptadores

        recursos = host._recursos_noticias_watchlist()

        assert recursos is not None
        assert recursos.disponivel() is True
        assert isinstance(recursos.painel, PainelNoticiasHeadless)
        assert callable(recursos.detectar_pendencias)

    def test_ia_disponivel_considera_adaptadores_de_noticias(self):
        host = _Host()
        host._noticias_adapters = SimpleNamespace(llm_available=lambda: True)
        assert host._ia_disponivel_watchlist() is True
