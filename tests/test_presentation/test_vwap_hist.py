"""Testes headless do painel de VWAP.

Montam o painel sem Tk (figura matplotlib pura e canvas stub) para cobrir a
gestão do estado de hover e a atualização repetida, que não dependem de
interface gráfica.
"""

import os
import tkinter as tk
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from matplotlib.figure import Figure

from flowscope.presentation.gui.charts.empty_state import create_empty
from flowscope.presentation.gui.charts.line_filter import (
    FILTRO_ABAIXO,
    FILTRO_ACIMA,
    FILTRO_TODOS,
    MENSAGEM_VAZIO_ABAIXO,
    MENSAGEM_VAZIO_ACIMA,
    OPCOES_FILTRO,
)
from flowscope.presentation.gui.app_tabs import TAB_CONTENT
from flowscope.presentation.gui.charts.vwap_hist import VWAPHistChart

needs_display = pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="Test requires a display (no DISPLAY env var)",
)

D1 = date(2025, 1, 1)
D2 = date(2025, 1, 2)


def _dia(dt: date, avg: float, minimo: float, maximo: float,
         ultimo: float, qty: int) -> dict:
    return {
        "date": dt,
        "avg_price": avg,
        "min_price": minimo,
        "max_price": maximo,
        "last_price": ultimo,
        "fin_instr_qty": qty,
    }


def _data() -> dict:
    return {
        "PETR4": {
            "vwap": {"period_vwap": 100},
            "daily_data": [
                _dia(D1, 105.0, 100.0, 110.0, 108.0, 10),
                _dia(D2, 95.0, 90.0, 100.0, 92.0, 20),
            ],
        }
    }


def _ticker(vwap: float, ultimo: float) -> dict:
    return {
        "vwap": {"period_vwap": vwap},
        "daily_data": [
            _dia(D1, vwap * 0.99, vwap * 0.98, vwap * 1.01, vwap, 10),
            _dia(D2, vwap * 1.01, vwap * 0.99, vwap * 1.02, ultimo, 20),
        ],
    }


def _data_multiplos() -> dict:
    return {
        "PETR4": _ticker(100, 110.0),
        "VALE3": _ticker(100, 92.0),
        "ITUB4": _ticker(100, 100.0),
    }


def _headless_chart() -> VWAPHistChart:
    """Monta o painel sem Tk, com figura matplotlib pura e canvas stub."""
    chart = object.__new__(VWAPHistChart)
    figure = Figure()
    axes = figure.add_subplot(111)
    chart._axes = axes
    chart._figure = figure
    chart._all_axes = [axes]
    chart._empty_label = create_empty(figure, [axes])
    chart._canvas = SimpleNamespace(draw=lambda: None, draw_idle=lambda: None)
    chart._hover_tickers = []
    chart._hover_vwaps = []
    chart._hover_buckets = []
    chart._hover_last_pct = []
    chart._violin_polygons = []
    chart._filtro = FILTRO_TODOS
    chart._ultimo_data = {}
    chart._filtro_combo = MagicMock()
    chart._filtro_var = SimpleNamespace(
        get=lambda: chart._filtro,
        set=lambda valor: setattr(chart, "_filtro", valor),
    )
    chart._annot = chart._create_annotation()
    return chart


class TestClearHoverState:
    def test_limpa_apos_store_com_tuplas(self):
        chart = _headless_chart()
        chart._store_hover_state(
            ("PETR4",), (100.0,), (((0.0,), (1.0,)),), (-5.0,)
        )
        chart._clear_hover_state()
        assert chart._hover_tickers == []
        assert chart._hover_vwaps == []
        assert chart._hover_buckets == []
        assert chart._hover_last_pct == []
        assert chart._violin_polygons == []

    def test_limpa_apos_store_com_listas(self):
        chart = _headless_chart()
        chart._store_hover_state(
            ["PETR4"], [100.0], [([0.0], [1.0])], [-5.0]
        )
        chart._clear_hover_state()
        assert chart._hover_tickers == []
        assert chart._hover_vwaps == []


class TestUpdateHeadless:
    def test_update_duas_vezes_nao_falha_e_mantem_estado(self):
        chart = _headless_chart()
        chart.update(_data())
        chart.update(_data())
        assert list(chart._hover_tickers) == ["PETR4"]
        assert list(chart._hover_last_pct) == [-8.0]
        assert chart._violin_polygons

    def test_update_vazio_exibe_estado_vazio(self):
        chart = _headless_chart()
        chart.update({})
        assert chart._empty_label.get_visible() is True
        assert chart._empty_label.get_text() == "Sem dados"
        assert chart._hover_tickers == []


class TestFiltroLinhaVwap:
    def test_todos_exibe_todos_os_tickers(self):
        chart = _headless_chart()
        chart.update(_data_multiplos())
        assert list(chart._hover_tickers) == ["PETR4", "VALE3", "ITUB4"]
        assert len(chart._violin_polygons) == 3

    def test_acima_exibe_apenas_desvio_positivo(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ACIMA
        chart.update(_data_multiplos())
        assert list(chart._hover_tickers) == ["PETR4"]
        assert len(chart._violin_polygons) == 1
        assert "PETR4" in chart._build_hover_text(0)
        assert chart._axes.get_ylim() == pytest.approx((-11.0, 11.0))

    def test_abaixo_exibe_apenas_desvio_negativo(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ABAIXO
        chart.update(_data_multiplos())
        assert list(chart._hover_tickers) == ["VALE3"]
        assert len(chart._violin_polygons) == 1
        assert "VALE3" in chart._build_hover_text(0)

    def test_zero_aparece_apenas_em_todos(self):
        dados = _data_multiplos()
        chart_acima = _headless_chart()
        chart_acima._filtro = FILTRO_ACIMA
        chart_acima.update(dados)
        chart_abaixo = _headless_chart()
        chart_abaixo._filtro = FILTRO_ABAIXO
        chart_abaixo.update(dados)
        chart_todos = _headless_chart()
        chart_todos.update(dados)
        assert "ITUB4" not in chart_acima._hover_tickers
        assert "ITUB4" not in chart_abaixo._hover_tickers
        assert list(chart_todos._hover_tickers) == ["PETR4", "VALE3", "ITUB4"]

    def test_filtro_vazio_acima_mantem_combo_ativo_e_mensagem_direcional(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ACIMA
        chart.update({"VALE3": _ticker(100, 92.0)})
        assert chart._empty_label.get_visible() is True
        assert chart._empty_label.get_text() == MENSAGEM_VAZIO_ACIMA
        assert chart._hover_tickers == []
        assert chart._filtro_combo.configure.call_args.kwargs["state"] == "readonly"

    def test_filtro_vazio_abaixo_mantem_combo_ativo_e_mensagem_direcional(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ABAIXO
        chart.update({"PETR4": _ticker(100, 110.0)})
        assert chart._empty_label.get_visible() is True
        assert chart._empty_label.get_text() == MENSAGEM_VAZIO_ABAIXO
        assert chart._hover_tickers == []
        assert chart._filtro_combo.configure.call_args.kwargs["state"] == "readonly"

    def test_update_vazio_reseta_mensagem_e_desabilita_combo(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ACIMA
        chart.update({"VALE3": _ticker(100, 92.0)})
        chart.update({})
        assert chart._empty_label.get_text() == "Sem dados"
        assert chart._filtro_combo.configure.call_args.kwargs["state"] == "disabled"

    def test_preserva_filtro_em_updates_repetidos(self):
        chart = _headless_chart()
        chart._filtro = FILTRO_ACIMA
        chart.update(_data_multiplos())
        chart.update(_data_multiplos())
        assert list(chart._hover_tickers) == ["PETR4"]

    def test_on_filtro_changed_reaplica_sobre_ultimo_data(self):
        chart = _headless_chart()
        chart.update(_data_multiplos())
        chart._filtro_var = SimpleNamespace(
            get=lambda: FILTRO_ABAIXO,
            set=lambda valor: None,
        )
        chart._on_filtro_changed()
        assert list(chart._hover_tickers) == ["VALE3"]

    def test_filtros_sao_independentes_entre_instancias(self):
        chart_a = _headless_chart()
        chart_b = _headless_chart()
        chart_a._filtro = FILTRO_ACIMA
        chart_a.update(_data_multiplos())
        chart_b.update(_data_multiplos())
        assert list(chart_a._hover_tickers) == ["PETR4"]
        assert list(chart_b._hover_tickers) == ["PETR4", "VALE3", "ITUB4"]


class TestOrientacaoVwap:
    def test_orientacao_menciona_filtro_e_criterio(self):
        _titulo, corpo = TAB_CONTENT[("Análise Geral", "VWAP")]
        texto = " ".join(parte for parte, _ in corpo)
        assert "Todos" in texto
        assert "Acima da linha" in texto
        assert "Abaixo da linha" in texto
        assert "último preço" in texto.lower()
        assert "VWAP do período" in texto
        assert "sobre a linha" in texto.lower()


class TestControlesFiltroVwap:
    @needs_display
    def test_combobox_readonly_e_troca_de_filtro(self):
        root = tk.Tk()
        try:
            chart = VWAPHistChart(root)
            assert chart._filtro_var.get() == FILTRO_TODOS
            assert list(chart._filtro_combo.cget("values")) == list(OPCOES_FILTRO)
            assert str(chart._filtro_combo.cget("state")) == "disabled"
            chart.update(_data_multiplos())
            assert str(chart._filtro_combo.cget("state")) == "readonly"
            chart._filtro_var.set(FILTRO_ACIMA)
            chart._on_filtro_changed()
            assert list(chart._hover_tickers) == ["PETR4"]
            chart._filtro_var.set(FILTRO_ABAIXO)
            chart._on_filtro_changed()
            assert list(chart._hover_tickers) == ["VALE3"]
        finally:
            root.destroy()
