"""Testes da filtragem pura do payload de performance."""

from flowscope.application.performance import (
    filtrar_payload,
    filtrar_payload_por_tickers,
)


def _ticker(nome: str, excesso: float = 1.0) -> dict:
    return {
        "ticker": nome,
        "ticker_return": 0.10,
        "index_return": 0.05,
        "excess_pp": excesso,
        "observations": 30,
        "suspicious_event": False,
    }


def _payload() -> dict:
    return {
        "benchmarks": ["IFIX", "IBOV", "IDIV"],
        "default": "IBOV",
        "ticker_types": {
            "HGLG11": "FII",
            "PETR4": "ACAO",
            "VALE3": "ACAO",
        },
        "results": {
            "IFIX": {
                "benchmark": "IFIX",
                "index_available": True,
                "return_basis": "total",
                "tickers": [_ticker("HGLG11")],
            },
            "IBOV": {
                "benchmark": "IBOV",
                "index_available": True,
                "return_basis": "price",
                "tickers": [_ticker("PETR4"), _ticker("VALE3")],
            },
            "IDIV": {
                "benchmark": "IDIV",
                "index_available": True,
                "return_basis": "total",
                "tickers": [_ticker("PETR4"), _ticker("VALE3")],
            },
        },
    }


class TestFiltrarPayloadBasico:
    def test_restringe_tipos_resultados_e_recalcula_benchmarks(self):
        payload = _payload()
        filtrado = filtrar_payload(payload, ["PETR4"])
        assert filtrado["benchmarks"] == ["IBOV", "IDIV"]
        assert filtrado["default"] == "IBOV"
        assert filtrado["ticker_types"] == {"PETR4": "ACAO"}
        assert [item["ticker"] for item in filtrado["results"]["IBOV"]["tickers"]] == [
            "PETR4"
        ]
        assert "IFIX" not in filtrado["results"]
        assert payload["benchmarks"] == ["IFIX", "IBOV", "IDIV"]

    def test_alias_exportado_aponta_para_o_mesmo_helper(self):
        assert filtrar_payload_por_tickers is filtrar_payload


class TestCenariosDeTipos:
    def test_somente_fiis_ativa_apenas_ifix_como_default(self):
        filtrado = filtrar_payload(_payload(), ["HGLG11"])
        assert filtrado["benchmarks"] == ["IFIX"]
        assert filtrado["default"] == "IFIX"
        assert set(filtrado["results"]) == {"IFIX"}

    def test_somente_acoes_ativa_ibov_e_idiv_com_default_ibov(self):
        filtrado = filtrar_payload(_payload(), ["VALE3"])
        assert filtrado["benchmarks"] == ["IBOV", "IDIV"]
        assert filtrado["default"] == "IBOV"
        assert set(filtrado["results"]) == {"IBOV", "IDIV"}

    def test_mistura_ativa_benchmarks_e_default_pelo_primeiro_ativo(self):
        fii_primeiro = filtrar_payload(_payload(), ["HGLG11", "PETR4"])
        assert fii_primeiro["benchmarks"] == ["IFIX", "IBOV", "IDIV"]
        assert fii_primeiro["default"] == "IFIX"
        acao_primeiro = filtrar_payload(_payload(), ["PETR4", "HGLG11"])
        assert acao_primeiro["benchmarks"] == ["IFIX", "IBOV", "IDIV"]
        assert acao_primeiro["default"] == "IBOV"

    def test_tickers_sem_tipo_ou_sem_dados_sao_ignorados(self):
        payload = _payload()
        payload["ticker_types"]["VALE3"] = "ACAO"
        payload["results"]["IBOV"]["tickers"] = [_ticker("PETR4")]
        filtrado = filtrar_payload(payload, ["PETR4", "BOVA11", "XXXX"])
        assert filtrado["ticker_types"] == {"PETR4": "ACAO"}
        assert [item["ticker"] for item in filtrado["results"]["IBOV"]["tickers"]] == [
            "PETR4"
        ]
        assert filtrado["results"]["IBOV"]["benchmark"] == "IBOV"
        assert filtrado["default"] == "IBOV"

    def test_ativo_elegivel_sem_resultado_mantem_benchmarks_mas_lista_vazia(self):
        payload = _payload()
        payload["results"]["IBOV"]["tickers"] = [_ticker("PETR4")]
        payload["results"]["IDIV"]["tickers"] = []
        filtrado = filtrar_payload(payload, ["VALE3"])
        assert filtrado["benchmarks"] == ["IBOV", "IDIV"]
        assert filtrado["default"] == "IBOV"
        assert filtrado["results"]["IBOV"]["tickers"] == []
        assert filtrado["results"]["IDIV"]["tickers"] == []

    def test_conjunto_ativo_vazio_remove_benchmarks_e_resultados(self):
        filtrado = filtrar_payload(_payload(), [])
        assert filtrado["benchmarks"] == []
        assert filtrado["default"] is None
        assert filtrado["ticker_types"] == {}
        assert filtrado["results"] == {}

    def test_apenas_ativos_nao_elegiveis_remove_benchmarks(self):
        filtrado = filtrar_payload(_payload(), ["BOVA11", "ABCD32"])
        assert filtrado["benchmarks"] == []
        assert filtrado["default"] is None
        assert filtrado["results"] == {}

    def test_preserva_index_available_e_return_basis(self):
        payload = _payload()
        payload["results"]["IFIX"]["index_available"] = False
        payload["results"]["IFIX"]["return_basis"] = "total"
        payload["results"]["IBOV"]["return_basis"] = "price"
        filtrado = filtrar_payload(payload, ["HGLG11", "PETR4"])
        assert filtrado["results"]["IFIX"]["index_available"] is False
        assert filtrado["results"]["IFIX"]["return_basis"] == "total"
        assert filtrado["results"]["IBOV"]["index_available"] is True
        assert filtrado["results"]["IBOV"]["return_basis"] == "price"

    def test_nao_muta_payload_original(self):
        payload = _payload()
        original = {
            chave: dict(valor) if isinstance(valor, dict) else valor
            for chave, valor in payload.items()
        }
        original_tickers = list(payload["results"]["IBOV"]["tickers"])
        filtrado = filtrar_payload(payload, ["PETR4"])
        assert payload["benchmarks"] == original["benchmarks"]
        assert payload["ticker_types"] == original["ticker_types"]
        assert payload["results"]["IBOV"]["tickers"] == original_tickers
        filtrado["results"]["IBOV"]["tickers"].clear()
        assert payload["results"]["IBOV"]["tickers"] == original_tickers

    def test_payload_ausente_ou_invalido_retorna_vazio(self):
        assert filtrar_payload(None, ["PETR4"])["benchmarks"] == []
        assert filtrar_payload({"benchmarks": "x"}, ["PETR4"])["results"] == {}
