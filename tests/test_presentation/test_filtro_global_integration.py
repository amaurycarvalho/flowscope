"""Testes headless da integração global do filtro de Fundamentos."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from flowscope.application.fundamental.filtros import (
    CONECTOR_E,
    OP_IGUAL,
    FiltroFundamental,
    RegraFiltro,
)
from flowscope.presentation.gui.app_actions import ActionsMixin
from flowscope.presentation.gui.charts.fundamental_table import FundamentalTablePanel


def _filtro_fii() -> FiltroFundamental:
    return FiltroFundamental(
        [RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)]
    )


def _host() -> ActionsMixin:
    host = ActionsMixin()
    host._ticker_list = SimpleNamespace(
        get_tickers=lambda: ["PETR4", "HGLG11", "VALE3"]
    )
    host._current_data = {
        "PETR4": {"daily_data": []},
        "HGLG11": {"daily_data": []},
        "VALE3": {"daily_data": []},
    }
    host._fundamental_data = {"PETR4": {}, "HGLG11": {}, "VALE3": {}}
    host._performance_data = {}
    host._filtro_fundamental = FiltroFundamental()
    host._ticker_charts = set()
    return host


class TestAtualizacaoMapaAposAvaliacoes:
    def test_novas_avaliacoes_recarregam_mapa_atual(self):
        host = _host()
        host._mapa_mental_panel = MagicMock()
        host.set_fundamental_avaliacoes_simplificadas({})
        host._mapa_mental_panel.recarregar.assert_called_once()
        host.set_fundamental_avaliacoes({})
        assert host._mapa_mental_panel.recarregar.call_count == 2


class TestTickersAtivos:
    def test_sem_regras_retorna_watchlist_completa(self):
        host = _host()
        assert host._tickers_ativos() == ["PETR4", "HGLG11", "VALE3"]

    def test_com_regras_retorna_subconjunto_ordenado_pela_watchlist(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        assert host._tickers_ativos() == ["HGLG11"]

    def test_regras_sem_fundamentos_deixam_conjunto_vazio(self):
        host = _host()
        host._fundamental_data = {}
        host._filtro_fundamental = _filtro_fii()
        assert host._tickers_ativos() == []

    def test_reaplica_apos_atualizacao_de_fundamentos_sem_recalcular(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        host._fundamental_data = {"PETR4": {}, "VALE3": {}}
        assert host._tickers_ativos() == []
        host._fundamental_data = {"PETR4": {}, "VALE3": {}, "HGLG11": {}}
        assert host._tickers_ativos() == ["HGLG11"]


class TestDoUpdateComFiltroGlobal:
    def test_painel_generico_recebe_apenas_dados_ativos(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        painel = MagicMock()
        host._do_update(painel)
        painel.update.assert_called_once_with({"HGLG11": {"daily_data": []}})

    def test_quadrantes_recebe_ativos_e_setas_com_um_ativo(self):
        from flowscope.presentation.gui.charts.quadrant_chart import QuadrantChart

        host = _host()
        host._filtro_fundamental = _filtro_fii()
        painel = object.__new__(QuadrantChart)
        painel.update = MagicMock()

        host._do_update(painel)

        painel.update.assert_called_once_with(
            {"HGLG11": {"daily_data": []}}, show_arrows=True
        )

    def test_correlation_usa_ativos_como_tickers(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        painel = MagicMock()
        host._correlation_network_panel = painel

        host._do_update(painel)

        painel.update.assert_called_once_with(
            {"HGLG11": {"daily_data": []}}, tickers=["HGLG11"]
        )

    def test_performance_recebe_payload_filtrado_e_recalcula_benchmarks(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        host._performance_data = {
            "benchmarks": ["IFIX", "IBOV"],
            "default": "IBOV",
            "ticker_types": {"HGLG11": "FII", "PETR4": "ACAO"},
            "results": {
                "IFIX": {
                    "benchmark": "IFIX",
                    "index_available": True,
                    "return_basis": "total",
                    "tickers": [{"ticker": "HGLG11", "excess_pp": 1.0}],
                },
                "IBOV": {
                    "benchmark": "IBOV",
                    "index_available": True,
                    "return_basis": "price",
                    "tickers": [{"ticker": "PETR4", "excess_pp": 2.0}],
                },
            },
        }
        painel = MagicMock()
        host._performance_panel = painel

        host._do_update(painel)

        payload = painel.update.call_args.args[0]
        assert payload["benchmarks"] == ["IFIX"]
        assert payload["default"] == "IFIX"
        assert list(payload["results"]) == ["IFIX"]
        assert payload["results"]["IFIX"]["tickers"][0]["ticker"] == "HGLG11"

    def test_fundamentos_recebe_apenas_ativos_e_sincroniza_selecao(self):
        host = _host()
        host._filtro_fundamental = _filtro_fii()
        painel = MagicMock(spec=FundamentalTablePanel)
        host._fundamental_table = painel
        host._sincronizar_selecao_fundamental = MagicMock()

        host._do_update(painel)

        painel.update.assert_called_once_with(
            {"HGLG11": {}}, filtro_ativo=True, avaliacoes={}
        )
        host._sincronizar_selecao_fundamental.assert_called_once()

    def test_fundamentos_recebe_colunas_visiveis_com_default_na(self):
        host = _host()
        painel = MagicMock(spec=FundamentalTablePanel)
        host._fundamental_table = painel
        host._sincronizar_selecao_fundamental = MagicMock()

        host._do_update(painel)

        visiveis = painel.set_visible_columns.call_args.args[0]
        assert {"ticker", "nome", "tipo"} <= visiveis
        assert "p" not in visiveis

    def test_aplicar_colunas_reexibe_coluna_na_em_nova_atualizacao(self):
        host = _host()
        host._aplicar_colunas_fundamental(
            frozenset({"ticker", "nome", "tipo", "p"})
        )
        painel = MagicMock(spec=FundamentalTablePanel)
        host._fundamental_table = painel
        host._sincronizar_selecao_fundamental = MagicMock()

        host._do_update(painel)

        visiveis = painel.set_visible_columns.call_args.args[0]
        assert "p" in visiveis
        assert "dividend_yield" not in visiveis

    def test_atualizar_filtro_global_atualiza_contador_e_painel_corrente(self):
        host = _host()
        host._update_ticker_counter = MagicMock()
        painel = MagicMock()
        host._resolve_current_chart = MagicMock(return_value=painel)
        host._deve_atualizar = MagicMock(return_value=True)
        host._do_update = MagicMock()

        host._atualizar_filtro_global()

        host._update_ticker_counter.assert_called_once()
        host._do_update.assert_called_once_with(painel)


class TestContadorComFiltroGlobal:
    def _counter_host(self, tickers, fundamental):
        from flowscope.presentation.gui.app_tab_actions import TabActionsMixin

        class _Host(ActionsMixin, TabActionsMixin):
            pass

        host = _Host()
        host._ticker_list = MagicMock()
        host._ticker_list.get_all_listbox_tickers.return_value = list(tickers)
        host._ticker_list.get_tickers.return_value = list(tickers)
        host._fundamental_data = fundamental
        host._current_data = {ticker: {} for ticker in tickers}
        host._filtro_fundamental = FiltroFundamental()
        host._resolve_current_chart = lambda: None
        return host

    def test_sem_filtro_exibe_total_da_watchlist(self):
        tickers = [f"T{i:02d}" for i in range(37)]
        host = self._counter_host(tickers, {})
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with("Tickers (37)")

    def test_filtro_ativo_exibe_ativos_sobre_total(self):
        tickers = ["PETR4", "HGLG11", "VALE3"]
        fundamental = {"PETR4": {}, "HGLG11": {}, "VALE3": {}}
        host = self._counter_host(tickers, fundamental)
        host._filtro_fundamental = _filtro_fii()
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with(
            "Exibindo 1 de 3 ativos"
        )

    def test_filtro_ativo_sem_fundamentos_exibe_zero_ativos(self):
        host = self._counter_host(["PETR4", "VALE3"], {})
        host._filtro_fundamental = _filtro_fii()
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with(
            "Exibindo 0 de 2 ativos"
        )

    def test_aplicar_e_limpar_filtro_atualizam_contador(self):
        tickers = ["PETR4", "HGLG11", "VALE3"]
        fundamental = {"PETR4": {}, "HGLG11": {}, "VALE3": {}}
        host = self._counter_host(tickers, fundamental)
        host._atualizar_filtro_global = MagicMock()
        host._aplicar_filtro_fundamental(_filtro_fii())
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with(
            "Exibindo 1 de 3 ativos"
        )
        host._aplicar_filtro_fundamental(FiltroFundamental())
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with("Tickers (3)")

    def test_aplicar_e_limpar_filtro_alternam_icone_do_botao(self):
        tickers = ["PETR4", "HGLG11"]
        fundamental = {"PETR4": {}, "HGLG11": {}}
        host = self._counter_host(tickers, fundamental)
        host._atualizar_filtro_global = MagicMock()
        host._aplicar_filtro_fundamental(_filtro_fii())
        host._ticker_list.set_filter_active.assert_called_with(True)
        host._aplicar_filtro_fundamental(FiltroFundamental())
        host._ticker_list.set_filter_active.assert_called_with(False)

    def test_atualizacao_de_dados_com_filtro_reaplica_contador(self):
        tickers = ["PETR4", "HGLG11"]
        fundamental = {"PETR4": {}, "VALE3": {}}
        host = self._counter_host(tickers, fundamental)
        host._filtro_fundamental = _filtro_fii()
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with(
            "Exibindo 0 de 2 ativos"
        )
        host._fundamental_data = {"PETR4": {}, "HGLG11": {}}
        host._update_ticker_counter()
        host._ticker_list.set_counter.assert_called_with(
            "Exibindo 1 de 2 ativos"
        )

    def test_limpar_filtro_restaura_payload_completo_de_performance(self):
        host = _host()
        painel = MagicMock()
        host._performance_panel = painel
        host._performance_data = {
            "benchmarks": ["IFIX", "IBOV", "IDIV"],
            "default": "IFIX",
            "ticker_types": {"HGLG11": "FII", "PETR4": "ACAO"},
            "results": {
                "IFIX": {
                    "benchmark": "IFIX",
                    "index_available": True,
                    "return_basis": "total",
                    "tickers": [{"ticker": "HGLG11"}],
                },
                "IBOV": {
                    "benchmark": "IBOV",
                    "index_available": True,
                    "return_basis": "price",
                    "tickers": [{"ticker": "PETR4"}],
                },
                "IDIV": {
                    "benchmark": "IDIV",
                    "index_available": True,
                    "return_basis": "total",
                    "tickers": [{"ticker": "PETR4"}],
                },
            },
        }
        host._do_update(painel)
        payload = painel.update.call_args.args[0]
        assert payload["benchmarks"] == ["IFIX", "IBOV", "IDIV"]
        assert set(payload["results"]) == {"IFIX", "IBOV", "IDIV"}


class TestOrientacoesFiltroGlobal:
    def _texto(self, chave):
        from flowscope.presentation.gui.app_tabs import TAB_CONTENT

        _titulo, corpo = TAB_CONTENT[chave]
        return " ".join(parte for parte, _estilo in corpo)

    def test_fundamentos_menciona_botao_e_escopo_global(self):
        texto = self._texto(("Análise Geral", "Fundamentos"))
        assert "Filtrar Fundamentos" in texto
        assert "tickers ativos" in texto
        assert "watchlist completa" in texto
        assert "VWAP" in texto and "Performance" in texto

    def test_vwap_menciona_filtro_global_e_local(self):
        texto = self._texto(("Análise Geral", "VWAP"))
        assert "filtro global" in texto
        assert "Exibir" in texto
        assert "tickers ativos" in texto

    def test_performance_menciona_filtro_global_e_benchmarks(self):
        texto = self._texto(("Análise Geral", "Performance"))
        assert "Filtrar Fundamentos" in texto
        assert "tickers ativos" in texto
        assert "benchmarks" in texto

    def test_rede_menciona_tickers_ativos(self):
        texto = self._texto(("Análise Geral", "Rede de Correlação"))
        assert "tickers ativos" in texto
        assert "filtro global" in texto
        assert "Filtrar Fundamentos" in texto

    def test_quadrantes_e_dominancia_mencionam_filtro_global(self):
        assert "filtro global" in self._texto(
            ("Análise Geral", "Quadrantes")
        )
        assert "filtro global" in self._texto(
            ("Análise Geral", "Dominância do Pregão")
        )


def _chart_vwap_headless():
    from datetime import date
    from types import SimpleNamespace

    from matplotlib.figure import Figure

    from flowscope.presentation.gui.charts.empty_state import create_empty
    from flowscope.presentation.gui.charts.vwap_hist import VWAPHistChart

    chart = object.__new__(VWAPHistChart)
    chart._figure = Figure()
    chart._axes = chart._figure.add_subplot(111)
    chart._all_axes = [chart._axes]
    chart._empty_label = create_empty(chart._figure, chart._all_axes)
    chart._canvas = SimpleNamespace(draw=lambda: None, draw_idle=lambda: None)
    chart._hover_tickers = []
    chart._hover_vwaps = []
    chart._hover_buckets = []
    chart._hover_last_pct = []
    chart._violin_polygons = []
    chart._filtro = "Todos"
    chart._ultimo_data = {}
    chart._filtro_combo = MagicMock()
    chart._filtro_var = SimpleNamespace(
        get=lambda: chart._filtro,
        set=lambda valor: setattr(chart, "_filtro", valor),
    )
    chart._annot = chart._create_annotation()
    return chart


def _ticker_vwap(preco: float, data):
    return {
        "vwap": {"period_vwap": 100.0},
        "daily_data": [
            {
                "date": data,
                "avg_price": 100.0,
                "min_price": 99.0,
                "max_price": 101.0,
                "last_price": preco,
                "fin_instr_qty": 10,
            }
        ],
    }


class TestSubAbasComFiltroGlobal:
    def test_vwap_real_restringe_aos_tickers_ativos(self):
        from datetime import date

        host = _host()
        dia = date(2026, 6, 25)
        host._current_data = {
            "PETR4": _ticker_vwap(110.0, dia),
            "HGLG11": _ticker_vwap(92.0, dia),
            "VALE3": _ticker_vwap(105.0, dia),
        }
        host._filtro_fundamental = _filtro_fii()
        chart = _chart_vwap_headless()

        host._do_update(chart)

        assert list(chart._hover_tickers) == ["HGLG11"]

    def test_dominancia_restringe_aos_tickers_ativos(self):
        from datetime import date
        from decimal import Decimal
        from types import SimpleNamespace

        from matplotlib.figure import Figure

        from flowscope.presentation.gui.charts.dominance_ranking import (
            DominanceRankingChart,
        )
        from flowscope.presentation.gui.charts.empty_state import create_empty

        dia = date(2026, 6, 25)
        host = _host()
        host._current_data = {
            "PETR4": {
                "all_indicators": {"clv": {dia: 0.5}},
                "money_flow_volume": Decimal("100"),
            },
            "HGLG11": {
                "all_indicators": {"clv": {dia: -0.5}},
                "money_flow_volume": Decimal("50"),
            },
        }
        host._filtro_fundamental = _filtro_fii()
        chart = object.__new__(DominanceRankingChart)
        chart._figure = Figure()
        chart._axes = chart._figure.add_subplot(111)
        chart._all_axes = [chart._axes]
        chart._empty_label = create_empty(chart._figure, chart._all_axes)
        chart._canvas = SimpleNamespace(draw=lambda: None, draw_idle=lambda: None)
        chart._hover_data = []
        chart._bars = None
        chart._circles = None
        chart._annot = chart._axes.annotate("", xy=(0, 0))

        host._do_update(chart)

        assert [linha.ticker for linha in chart._hover_data] == ["HGLG11"]

    def test_rede_real_restringe_aos_tickers_ativos(self):
        from datetime import date, timedelta

        from flowscope.presentation.gui.charts.correlation_network_panel import (
            CorrelationNetworkFigure,
        )

        base = date(2026, 1, 5)
        dias = [base + timedelta(days=i) for i in range(45)]
        current = {
            ticker: {
                "daily_data": [
                    {"date": dia, "last_price": 10.0 + i * 0.1}
                    for i, dia in enumerate(dias)
                ]
            }
            for ticker in ("PETR4", "HGLG11", "VALE3")
        }
        host = _host()
        host._current_data = current
        host._fundamental_data = {"HGLG11": {}, "VALE3": {}}
        host._filtro_fundamental = _filtro_fii()
        chart = object.__new__(CorrelationNetworkFigure)
        chart.__init__()
        chart._draw = lambda: None
        host._correlation_network_panel = chart

        host._do_update(chart)

        assert chart._resultado is not None
        assert chart._resultado.tickers == ("HGLG11",)

    def test_carga_continua_usando_watchlist_completa(self):
        from flowscope.presentation.gui.app_status import StatusMixin

        host = type("Host", (StatusMixin,), {})()
        host._ticker_list = MagicMock()
        host._ticker_list.get_all_listbox_tickers.return_value = [
            "PETR4",
            "HGLG11",
        ]
        host._filtro_fundamental = _filtro_fii()
        assert host.get_current_tickers() == ["PETR4", "HGLG11"]
