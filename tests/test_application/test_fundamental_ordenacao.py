"""Testes headless da ordenação das linhas da tabela de Fundamentos."""

import pytest

from flowscope.application.fundamental.formatters import NA
from flowscope.application.fundamental.linhas import _COLUNAS
from flowscope.application.fundamental.ordenacao import (
    chave_ordenacao,
    ordenar_tickers,
)


def _linha(ticker: str, **valores: object) -> tuple[str, ...]:
    """Monta uma linha completa com ``N/A`` nas colunas não informadas."""
    dados = {coluna_id: NA for coluna_id, _cabecalho in _COLUNAS}
    dados["ticker"] = ticker
    dados.update(valores)
    return tuple(str(dados[coluna_id]) for coluna_id, _ in _COLUNAS)


def _ordenar(
    coluna_id: str,
    valores: list[str],
    *,
    decrescente: bool = False,
) -> list[str]:
    """Ordena linhas sintéticas identificadas como ``T00``, ``T01``, ..."""
    linhas = [
        _linha(f"T{indice:02d}", **{coluna_id: valor})
        for indice, valor in enumerate(valores)
    ]
    return ordenar_tickers(linhas, coluna_id, decrescente=decrescente)


class TestChavesOrdenacao:
    def test_percentual_formatado_ordena_numericamente(self) -> None:
        valores = ["10,00%", "8,16%", "N/A"]
        assert _ordenar("dividend_yield", valores) == ["T01", "T00", "T02"]
        assert _ordenar("dividend_yield", valores, decrescente=True) == [
            "T00",
            "T01",
            "T02",
        ]

    @pytest.mark.parametrize(
        ("coluna_id", "valores", "esperado"),
        [
            ("p", ["1.234,56", "999,99"], ["T01", "T00"]),
            (
                "patrimonio",
                ["R$ 2,94 bi", "R$ 150,00 mi", "R$ 999,00"],
                ["T02", "T01", "T00"],
            ),
            ("p_vp", ["12,25x", "9,50x"], ["T01", "T00"]),
            ("sir", ["5,0d", "12,0d"], ["T00", "T01"]),
            ("cotas", ["1.000", "900"], ["T01", "T00"]),
        ],
    )
    def test_valores_monetarios_razoes_dias_e_quantidades(
        self,
        coluna_id: str,
        valores: list[str],
        esperado: list[str],
    ) -> None:
        assert _ordenar(coluna_id, valores) == esperado
        assert _ordenar(coluna_id, valores, decrescente=True) == list(
            reversed(esperado)
        )

    @pytest.mark.parametrize("coluna_id", ["ultima_data_com", "data_referencia"])
    def test_datas_sao_cronologicas(self, coluna_id: str) -> None:
        valores = ["10/07/2026", "02/01/2026", "N/A"]
        assert _ordenar(coluna_id, valores) == ["T01", "T00", "T02"]
        assert _ordenar(coluna_id, valores, decrescente=True) == [
            "T00",
            "T01",
            "T02",
        ]

    @pytest.mark.parametrize(
        ("coluna_id", "valores", "esperado"),
        [
            (
                "tendencia_dividendo",
                ["Forte Alta", "Forte Queda", "Estável"],
                ["T01", "T02", "T00"],
            ),
            ("ffo_trend", ["Leve Alta", "Leve Queda"], ["T01", "T00"]),
            (
                "volume_shorts",
                ["Alto", "Muito Baixo", "Inexistente"],
                ["T02", "T01", "T00"],
            ),
            ("risco_fechamento", ["Muito Alto", "Baixo"], ["T01", "T00"]),
            (
                "classe_cotistas",
                ["Gigante", "Micro", "Pequeno"],
                ["T01", "T02", "T00"],
            ),
            ("classe_patrimonio", ["Muito grande", "Micro"], ["T01", "T00"]),
        ],
    )
    def test_ordem_semantica_das_classificacoes_ordinais(
        self,
        coluna_id: str,
        valores: list[str],
        esperado: list[str],
    ) -> None:
        assert _ordenar(coluna_id, valores) == esperado
        assert _ordenar(coluna_id, valores, decrescente=True) == list(
            reversed(esperado)
        )

    def test_texto_ignora_maiusculas_e_preserva_empates(self) -> None:
        valores = ["Beta", "alpha", "BETA"]
        assert _ordenar("nome", valores) == ["T01", "T00", "T02"]
        assert _ordenar("nome", valores, decrescente=True) == [
            "T00",
            "T02",
            "T01",
        ]

    def test_na_fica_ao_final_em_coluna_textual(self) -> None:
        valores = ["N/A", "Zeta", "Alpha"]
        assert _ordenar("nome", valores) == ["T02", "T01", "T00"]
        assert _ordenar("nome", valores, decrescente=True) == [
            "T01",
            "T02",
            "T00",
        ]

    def test_empates_mantem_ordem_estavel_nas_duas_direcoes(self) -> None:
        valores = ["10,00%", "10,00%", "5,00%"]
        assert _ordenar("dividend_yield", valores) == ["T02", "T00", "T01"]
        assert _ordenar("dividend_yield", valores, decrescente=True) == [
            "T00",
            "T01",
            "T02",
        ]

    def test_rotulo_ordinal_desconhecido_ordena_como_texto(self) -> None:
        valores = ["Desconhecido", "Alto"]
        assert _ordenar("volume_shorts", valores) == ["T01", "T00"]

    def test_ordenar_nao_muta_linhas_de_entrada(self) -> None:
        linhas = [
            _linha("BBB", dividend_yield="5,00%"),
            _linha("AAA", dividend_yield="10,00%"),
        ]
        antes = tuple(linhas)
        assert ordenar_tickers(linhas, "dividend_yield") == ["BBB", "AAA"]
        assert tuple(linhas) == antes

    def test_todas_as_colunas_possuem_tratamento_de_ordenacao(self) -> None:
        valores_a = {
            coluna_id: "valor 1"
            for coluna_id, _cabecalho in _COLUNAS
            if coluna_id != "ticker"
        }
        valores_b = {
            coluna_id: "valor 2"
            for coluna_id, _cabecalho in _COLUNAS
            if coluna_id != "ticker"
        }
        linhas = [
            _linha("AAA", **valores_a),
            _linha("BBB", **valores_b),
        ]
        for coluna_id, _cabecalho in _COLUNAS:
            assert chave_ordenacao(coluna_id, "valor 2") is not None
            ordem = ordenar_tickers(linhas, coluna_id)
            assert sorted(ordem) == ["AAA", "BBB"]
            assert sorted(
                ordenar_tickers(linhas, coluna_id, decrescente=True)
            ) == ["AAA", "BBB"]
