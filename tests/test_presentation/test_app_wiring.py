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
