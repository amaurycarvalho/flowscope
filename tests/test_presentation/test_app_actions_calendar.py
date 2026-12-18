from datetime import date
from unittest.mock import MagicMock, patch

from flowscope.presentation.gui.app_actions import ActionsMixin


class _Host(ActionsMixin):
    def __init__(self):
        self._date_entry = MagicMock()
        self._controller = MagicMock()


def test_on_today_delega_para_controller():
    host = _Host()
    host._on_today()
    host._controller.on_today.assert_called_once_with()


def test_fallback_de_referencia_usa_data_local():
    host = _Host()
    del host._date_entry
    with patch("flowscope.presentation.gui.app_actions.date") as fake_date:
        fake_date.today.return_value = date(2026, 10, 31)
        assert host._data_referencia() == date(2026, 10, 31)


def test_on_load_data_ignorado_durante_edicao_watchlist():
    host = _Host()
    host._ticker_list = MagicMock()
    host._ticker_list.em_modo_edicao.return_value = True

    host._on_load_data()

    host._controller.on_load_data.assert_not_called()


def test_mudanca_de_periodo_nao_recarrega_durante_edicao_watchlist():
    host = _Host()
    host._ticker_list = MagicMock()
    host._ticker_list.em_modo_edicao.return_value = True
    host._period_var = MagicMock()
    host._period_var.get.return_value = "Últimos 30 dias"
    host._PERIOD_STATUS = {}
    host._current_data = {"PETR4": {}}

    host._on_period_combo_changed()

    host._controller.on_load_data.assert_not_called()


def test_mudanca_de_amostragem_nao_recarrega_durante_edicao_watchlist():
    host = _Host()
    host._ticker_list = MagicMock()
    host._ticker_list.em_modo_edicao.return_value = True
    host._sampling_var = MagicMock()
    host._sampling_var.get.return_value = "Fibonacci"
    host._SAMPLING_STATUS = {}
    host._sampling_label = MagicMock()
    host._current_data = {"PETR4": {}}

    host._on_sampling_combo_changed()

    host._controller.on_load_data.assert_not_called()
