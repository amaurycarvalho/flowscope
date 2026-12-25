"""Testes da ligação do término de jobs ao apresentador."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from flowscope.presentation.gui.app_ticker_panel_builder import (
    _provider_avaliacoes_mapa,
)
from flowscope.presentation.gui.app_wiring import WiringMixin
from flowscope.presentation.gui.background.events import Outcome
from flowscope.presentation.gui.background.job import JobHandle, Politica


class _WireHost(WiringMixin):
    def __init__(self, presenter) -> None:
        self._presenter = presenter


def _handle(
    *, cancelavel: bool, outcome: Outcome, reportada: bool, substituido: bool = False
) -> JobHandle:
    handle = JobHandle(
        id=1, grupo="g", politica=Politica.PARALLEL, cancelavel=cancelavel
    )
    handle.outcome = outcome
    handle.falha_reportada = reportada
    handle.substituido = substituido
    return handle


class TestTerminoBackground:
    def test_entrega_desfecho_e_falha_reportada(self):
        presenter = MagicMock()
        host = _WireHost(presenter)
        handle = _handle(
            cancelavel=True, outcome=Outcome.FALHA, reportada=True
        )

        host._on_background_terminado(handle)

        presenter.job_cancelavel_finalizado.assert_called_once()
        presenter.exit.assert_called_once_with(Outcome.FALHA, True)

    def test_job_nao_cancelavel_nao_mexe_no_botao(self):
        presenter = MagicMock()
        host = _WireHost(presenter)
        handle = _handle(
            cancelavel=False, outcome=Outcome.SUCESSO, reportada=False
        )

        host._on_background_terminado(handle)

        presenter.job_cancelavel_finalizado.assert_not_called()
        presenter.exit.assert_called_once_with(Outcome.SUCESSO, False)

    def test_job_substituido_nao_reporta_cancelamento(self):
        presenter = MagicMock()
        host = _WireHost(presenter)
        handle = _handle(
            cancelavel=True,
            outcome=Outcome.CANCELADO,
            reportada=False,
            substituido=True,
        )

        host._on_background_terminado(handle)

        presenter.job_cancelavel_finalizado.assert_called_once()
        presenter.exit.assert_called_once_with(None, False)


class TestWiringAvaliacaoFundamental:
    def _host_com_nucleo(self, perfil: str) -> WiringMixin:
        class _Host(WiringMixin):
            def __init__(self) -> None:
                self._prefs = {"fundamental_profile": perfil}
                self._nucleo = SimpleNamespace(
                    history_store=object(),
                    fundamental_rating_store=object(),
                    fundamental_simplificado_rating_store=object(),
                    guidance_store=object(),
                )

        return _Host()

    def test_ligacao_antecipada_usa_perfil_configurado(self):
        host = self._host_com_nucleo("GB_COMPLETE_V1")
        perfil = host._wire_fundamental_avaliacoes()
        assert perfil == "gb_complete_v1"
        assert host._fundamental_profile == "gb_complete_v1"
        assert host._fundamental_avaliacoes_provider.perfil_padrao == (
            "gb_complete_v1"
        )

    def test_provider_do_mapa_resolvido_sob_demanda(self):
        host = self._host_com_nucleo("gb_simple_v1")
        provider = _provider_avaliacoes_mapa(host)
        assert provider is not None
        assert host._fundamental_avaliacoes_provider is provider
        assert provider.perfil_padrao == "gb_simple_v1"


def test_agenda_migracao_automatica_usa_assinatura_do_background():
    from flowscope.presentation.gui.background.manager import BackgroundManager

    orq = SimpleNamespace(executar=MagicMock())
    nucleo = SimpleNamespace(migration_orchestrator=orq)
    bg = BackgroundManager()
    bg._iniciar = MagicMock()
    host = _WireHost(MagicMock())

    host._agendar_migracao_automatica(nucleo, bg)

    bg._iniciar.assert_called_once()
    trabalho = bg._iniciar.call_args.args[0].trabalho
    trabalho(None)
    orq.executar.assert_called_once()


def test_migracao_automatica_abre_dialogo_e_registra_progresso(monkeypatch):
    from flowscope.application.migracao_automatica import (
        EventoProgressoMigracao,
    )
    from flowscope.presentation.gui.background.events import (
        Outcome,
        Progresso,
        Termino,
    )

    class _DialogoFake:
        instancias: list["_DialogoFake"] = []

        def __init__(self, parent, *, total=1, auto_fechar_ms=1500):
            del parent, auto_fechar_ms
            self.total = total
            self.eventos = []
            self.linhas = []
            self.mostrado = False
            self.concluido = None
            self.instancias.append(self)

        def mostrar_modal(self):
            self.mostrado = True

        def registrar_evento(self, evento):
            self.eventos.append(evento)

        def registrar_linha(self, mensagem, nivel="info"):
            self.linhas.append((mensagem, nivel))

        def concluir(self, outcome=None):
            self.concluido = outcome

    monkeypatch.setattr(
        "flowscope.presentation.gui.migracao_dialog.MigracaoDialog",
        _DialogoFake,
    )

    class _Orquestrador:
        def __init__(self):
            self.recebeu_callback = False

        def dominios_pendentes(self):
            return ("mercado",)

        def executar(self, *, ao_progresso=None):
            self.recebeu_callback = callable(ao_progresso)
            ao_progresso(
                EventoProgressoMigracao(
                    "mercado",
                    "importacao",
                    "Mercado: importando dados legados...",
                    0,
                    3,
                )
            )
            ao_progresso(
                EventoProgressoMigracao(
                    "mercado",
                    "cutover",
                    "Mercado: ativado em SQLite.",
                    3,
                    3,
                    "success",
                )
            )
            ao_progresso(
                EventoProgressoMigracao(
                    None,
                    "concluido",
                    "Migração automática concluída.",
                    3,
                    3,
                    "success",
                )
            )
            return SimpleNamespace(sucesso=True, falhas=(), bloqueado=False)

    class _Housekeeping:
        def __init__(self):
            self.chamadas = 0

        def executar(self, **kwargs):
            self.chamadas += 1
            assert kwargs["automatico"] is True
            return {
                "sucesso": True,
                "bloqueado": False,
                "removidos": 2,
                "preservados": 5,
                "falhas": 0,
            }

    class _BackgroundFake:
        def __init__(self):
            self.trabalho = None
            self.kwargs = {}

        def submit(self, trabalho, **kwargs):
            self.trabalho = trabalho
            self.kwargs = kwargs

    class _HostDialogo(_WireHost):
        def __init__(self, presenter):
            super().__init__(presenter)
            self.agendados = []

        def after(self, ms, callback):
            self.agendados.append((ms, callback))
            callback()

    class _ContextoFake:
        def __init__(self, background):
            self.background = background

        def progress(self, detalhe="", atual=None, total=None, dados=None):
            callback = self.background.kwargs.get("ao_progresso")
            if callback is not None:
                callback(
                    Progresso(
                        detalhe=detalhe,
                        atual=atual,
                        total=total,
                        dados=dados,
                    )
                )

    orquestrador = _Orquestrador()
    housekeeping = _Housekeeping()
    nucleo = SimpleNamespace(
        migration_orchestrator=orquestrador,
        housekeeping_service=housekeeping,
    )
    host = _HostDialogo(MagicMock())
    background = _BackgroundFake()

    host._agendar_migracao_automatica(nucleo, background)

    assert len(_DialogoFake.instancias) == 1
    dialogo = _DialogoFake.instancias[0]
    assert dialogo.total == 3
    assert dialogo.mostrado is True
    assert host.agendados and host.agendados[0][0] == 120

    background.trabalho(_ContextoFake(background))
    background.kwargs["ao_termino"](Termino(outcome=Outcome.SUCESSO))

    assert orquestrador.recebeu_callback is True
    assert housekeeping.chamadas == 1
    assert len(dialogo.eventos) == 5
    assert dialogo.eventos[0].mensagem == "Mercado: importando dados legados..."
    assert dialogo.eventos[2].atual == 3
    assert dialogo.eventos[3].etapa == "housekeeping"
    assert "Limpeza automática: 2 arquivo(s) removido(s), 5 preservado(s)." in (
        dialogo.eventos[-1].mensagem
    )
    assert dialogo.concluido is Outcome.SUCESSO


def test_migracao_sem_pendencias_nao_abre_dialogo(monkeypatch):
    class _DialogoProibido:
        def __init__(self, *args, **kwargs):
            raise AssertionError("diálogo não deveria ser criado")

    monkeypatch.setattr(
        "flowscope.presentation.gui.migracao_dialog.MigracaoDialog",
        _DialogoProibido,
    )

    class _Orquestrador:
        def __init__(self):
            self.chamadas = 0

        def dominios_pendentes(self):
            return ()

        def executar(self, *, ao_progresso=None):
            del ao_progresso
            self.chamadas += 1
            return SimpleNamespace(sucesso=True, falhas=(), bloqueado=False)

    class _BackgroundFake:
        def __init__(self):
            self.trabalho = None

        def submit(self, trabalho, **kwargs):
            del kwargs
            self.trabalho = trabalho

    orquestrador = _Orquestrador()
    nucleo = SimpleNamespace(migration_orchestrator=orquestrador)
    background = _BackgroundFake()
    host = _WireHost(MagicMock())

    host._agendar_migracao_automatica(nucleo, background)
    background.trabalho(None)

    assert orquestrador.chamadas == 1
