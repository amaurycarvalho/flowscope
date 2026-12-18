from unittest.mock import MagicMock

from flowscope.presentation.gui.charts.line_filter import (
    FILTRO_ABAIXO,
    FILTRO_ACIMA,
    FILTRO_TODOS,
    MENSAGEM_VAZIO_ABAIXO,
    MENSAGEM_VAZIO_ACIMA,
    OPCOES_FILTRO,
)
from flowscope.presentation.gui.charts.performance_panel import (
    AVISO_EVENTO,
    MENSAGEM_BENCHMARK_INDISPONIVEL,
    MENSAGEM_SEM_DADOS,
    MENSAGEM_SEM_ELEGIVEIS,
    PerformanceFigure,
    PerformancePanel,
)


def _payload(suspicious: bool = False) -> dict:
    return {
        "benchmarks": ["IFIX", "IBOV"],
        "default": "IBOV",
        "results": {
            "IBOV": {
                "benchmark": "IBOV",
                "index_available": True,
                "return_basis": "price",
                "tickers": [
                    {
                        "ticker": "PETR4",
                        "ticker_return": 0.12,
                        "index_return": 0.10,
                        "excess_pp": 2.0,
                        "observations": 3,
                        "suspicious_event": suspicious,
                    },
                    {
                        "ticker": "VALE3",
                        "ticker_return": 0.05,
                        "index_return": 0.10,
                        "excess_pp": -5.0,
                        "observations": 3,
                        "suspicious_event": False,
                    },
                ],
            }
        },
    }


def _payload_filtro() -> dict:
    payload = _payload()
    payload["results"]["IBOV"]["tickers"].append(
        {
            "ticker": "ITUB4",
            "ticker_return": 0.10,
            "index_return": 0.10,
            "excess_pp": 0.0,
            "observations": 3,
            "suspicious_event": False,
        }
    )
    return payload


def _payload_dois_benchmarks() -> dict:
    payload = _payload_filtro()
    payload["results"]["IFIX"] = {
        "benchmark": "IFIX",
        "index_available": True,
        "return_basis": "total",
        "tickers": [
            {
                "ticker": "HGLG11",
                "ticker_return": 0.08,
                "index_return": 0.05,
                "excess_pp": 3.0,
                "observations": 3,
                "suspicious_event": False,
            },
            {
                "ticker": "KNRI11",
                "ticker_return": 0.03,
                "index_return": 0.05,
                "excess_pp": -2.0,
                "observations": 3,
                "suspicious_event": False,
            },
        ],
    }
    return payload


class TestPerformanceFigure:
    def test_desenha_barras(self):
        figura = PerformanceFigure()
        figura.update(_payload())
        assert figura.benchmark_atual() == "IBOV"
        assert len(figura._bars) == 2
        assert "Excesso vs IBOV (p.p.)" in figura._ax.get_ylabel()
        assert not figura._empty_label.get_visible()

    def test_hover_com_retornos(self):
        figura = PerformanceFigure()
        figura.update(_payload())
        texto = figura.hover_text(0)
        assert "PETR4" in texto
        assert "+12,00%" in texto
        assert "+10,00%" in texto
        assert "+2,00 p.p." in texto
        assert AVISO_EVENTO not in texto

    def test_hover_com_aviso_de_evento(self):
        figura = PerformanceFigure()
        figura.update(_payload(suspicious=True))
        assert AVISO_EVENTO in figura.hover_text(0)

    def test_usa_benchmark_solicitado(self):
        figura = PerformanceFigure()
        figura.update(_payload(), benchmark="IFIX")
        assert figura.benchmark_atual() == "IFIX"

    def test_estado_vazio_sem_dados(self):
        figura = PerformanceFigure()
        figura.update({})
        assert figura._empty_label.get_visible()
        assert figura._empty_label.get_text() == MENSAGEM_SEM_DADOS

    def test_benchmark_indisponivel(self):
        figura = PerformanceFigure()
        payload = _payload()
        payload["results"]["IBOV"]["index_available"] = False
        figura.update(payload)
        assert figura._empty_label.get_text() == MENSAGEM_BENCHMARK_INDISPONIVEL

    def test_sem_tickers_elegiveis(self):
        figura = PerformanceFigure()
        payload = _payload()
        payload["results"]["IBOV"]["tickers"] = []
        figura.update(payload)
        assert figura._empty_label.get_text() == MENSAGEM_SEM_ELEGIVEIS

    def test_reset(self):
        figura = PerformanceFigure()
        figura.update(_payload())
        figura.reset()
        assert figura._empty_label.get_text() == MENSAGEM_SEM_DADOS

    def test_get_figure_para_copia(self):
        figura = PerformanceFigure()
        assert figura.get_figure() is figura._figure

    def test_excesso_invalido_nao_quebra(self, caplog):
        figura = PerformanceFigure()
        payload = _payload()
        payload["results"]["IBOV"]["tickers"][0]["excess_pp"] = "abc"
        figura.update(payload)
        assert len(figura._bars) == 2
        assert "excesso inválido" in caplog.text

    def test_filtro_acima_exibe_apenas_excesso_positivo(self):
        figura = PerformanceFigure()
        figura.update(_payload_filtro())
        figura.set_filtro(FILTRO_ACIMA)
        assert len(figura._bars) == 1
        assert figura._hover[0]["ticker"] == "PETR4"

    def test_filtro_abaixo_exibe_apenas_excesso_negativo(self):
        figura = PerformanceFigure()
        figura.update(_payload_filtro())
        figura.set_filtro(FILTRO_ABAIXO)
        assert len(figura._bars) == 1
        assert figura._hover[0]["ticker"] == "VALE3"

    def test_excesso_zero_aparece_apenas_em_todos(self):
        figura = PerformanceFigure()
        figura.update(_payload_filtro())
        figura.set_filtro(FILTRO_ACIMA)
        assert "ITUB4" not in [item["ticker"] for item in figura._hover]
        figura.set_filtro(FILTRO_ABAIXO)
        assert "ITUB4" not in [item["ticker"] for item in figura._hover]
        figura.set_filtro(FILTRO_TODOS)
        assert [item["ticker"] for item in figura._hover] == [
            "PETR4",
            "VALE3",
            "ITUB4",
        ]

    def test_filtro_vazio_acima_exibe_mensagem_direcional(self):
        figura = PerformanceFigure()
        payload = _payload()
        payload["results"]["IBOV"]["tickers"] = payload["results"]["IBOV"][
            "tickers"
        ][1:]
        figura.update(payload)
        figura.set_filtro(FILTRO_ACIMA)
        assert figura._empty_label.get_visible()
        assert figura._empty_label.get_text() == MENSAGEM_VAZIO_ACIMA
        assert MENSAGEM_VAZIO_ACIMA != MENSAGEM_SEM_DADOS
        assert MENSAGEM_VAZIO_ACIMA != MENSAGEM_SEM_ELEGIVEIS
        assert MENSAGEM_VAZIO_ACIMA != MENSAGEM_BENCHMARK_INDISPONIVEL

    def test_filtro_vazio_abaixo_exibe_mensagem_direcional(self):
        figura = PerformanceFigure()
        payload = _payload()
        payload["results"]["IBOV"]["tickers"] = payload["results"]["IBOV"][
            "tickers"
        ][:1]
        figura.update(payload)
        figura.set_filtro(FILTRO_ABAIXO)
        assert figura._empty_label.get_visible()
        assert figura._empty_label.get_text() == MENSAGEM_VAZIO_ABAIXO

    def test_troca_de_benchmark_preserva_filtro(self):
        figura = PerformanceFigure()
        payload = _payload_dois_benchmarks()
        figura.update(payload)
        figura.set_filtro(FILTRO_ACIMA)
        assert [item["ticker"] for item in figura._hover] == ["PETR4"]
        figura.update(payload, benchmark="IFIX")
        assert figura._filtro == FILTRO_ACIMA
        assert [item["ticker"] for item in figura._hover] == ["HGLG11"]
        assert figura._resultado("IFIX")["tickers"][1]["ticker"] == "KNRI11"

    def test_update_preserva_filtro(self):
        figura = PerformanceFigure()
        figura.update(_payload_filtro())
        figura.set_filtro(FILTRO_ABAIXO)
        figura.update(_payload_filtro())
        assert figura._filtro == FILTRO_ABAIXO
        assert [item["ticker"] for item in figura._hover] == ["VALE3"]

    def test_filtro_nao_altera_benchmark_atual(self):
        figura = PerformanceFigure()
        figura.update(_payload_dois_benchmarks())
        figura.set_filtro(FILTRO_ABAIXO)
        assert figura.benchmark_atual() == "IBOV"

    def test_set_filtro_sem_dados_apenas_guarda_estado(self):
        figura = PerformanceFigure()
        figura.set_filtro(FILTRO_ACIMA)
        assert figura._filtro == FILTRO_ACIMA
        assert figura._bars == []


class TestCombobox:
    def _panel(self) -> PerformancePanel:
        painel = PerformancePanel.__new__(PerformancePanel)
        painel._combo = MagicMock()
        painel._benchmark_var = MagicMock()
        painel._benchmark_var.get.return_value = ""
        return painel

    def test_opcoes_e_default(self):
        painel = self._panel()
        painel._aplicar_combobox(_payload())
        assert ("values", ["IFIX", "IBOV"]) in [
            call.args for call in painel._combo.__setitem__.call_args_list
        ]
        assert ("state", "readonly") in [
            call.args for call in painel._combo.__setitem__.call_args_list
        ]
        painel._benchmark_var.set.assert_called_once_with("IBOV")

    def test_default_pelo_payload(self):
        painel = self._panel()
        dados = _payload()
        dados["default"] = "IFIX"
        painel._aplicar_combobox(dados)
        painel._benchmark_var.set.assert_called_once_with("IFIX")

    def test_sem_opcoes_desabilita(self):
        painel = self._panel()
        painel._aplicar_combobox({"benchmarks": [], "default": None})
        assert ("state", "disabled") in [
            call.args for call in painel._combo.__setitem__.call_args_list
        ]
        painel._benchmark_var.set.assert_called_once_with("")


class TestComboboxFiltro:
    def _panel(self) -> PerformancePanel:
        painel = PerformancePanel.__new__(PerformancePanel)
        painel._filtro_combo = MagicMock()
        painel._filtro_var = MagicMock()
        painel._filtro_var.get.return_value = FILTRO_TODOS
        painel._filtro = FILTRO_TODOS
        painel._benchmark = "IBOV"
        return painel

    def test_opcoes_e_default(self):
        painel = self._panel()
        painel._aplicar_combobox_filtro(_payload())
        assert ("values", list(OPCOES_FILTRO)) in [
            call.args
            for call in painel._filtro_combo.__setitem__.call_args_list
        ]
        assert ("state", "readonly") in [
            call.args
            for call in painel._filtro_combo.__setitem__.call_args_list
        ]
        painel._filtro_var.set.assert_called_once_with(FILTRO_TODOS)

    def test_sem_benchmarks_desabilita(self):
        painel = self._panel()
        painel._aplicar_combobox_filtro({"benchmarks": []})
        assert ("state", "disabled") in [
            call.args
            for call in painel._filtro_combo.__setitem__.call_args_list
        ]
        painel._filtro_var.set.assert_called_once_with(FILTRO_TODOS)

    def test_preserva_filtro_valido(self):
        painel = self._panel()
        painel._filtro_var.get.return_value = FILTRO_ABAIXO
        painel._aplicar_combobox_filtro(_payload())
        assert painel._filtro == FILTRO_ABAIXO
        painel._filtro_var.set.assert_called_once_with(FILTRO_ABAIXO)

    def test_valor_invalido_volta_para_todos(self):
        painel = self._panel()
        painel._filtro_var.get.return_value = "Outro"
        painel._aplicar_combobox_filtro(_payload())
        assert painel._filtro == FILTRO_TODOS
        painel._filtro_var.set.assert_called_once_with(FILTRO_TODOS)

    def test_on_filtro_changed_redesenha_benchmark_atual(self):
        painel = self._panel()
        painel._filtro_var.get.return_value = FILTRO_ACIMA
        painel._render_benchmark = MagicMock()
        painel._on_filtro_changed()
        assert painel._filtro == FILTRO_ACIMA
        painel._render_benchmark.assert_called_once_with("IBOV")
