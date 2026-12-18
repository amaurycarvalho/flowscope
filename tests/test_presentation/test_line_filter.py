"""Testes do helper compartilhado de filtro de exibição por linha."""

from flowscope.presentation.gui.charts.line_filter import (
    FILTRO_ABAIXO,
    FILTRO_ACIMA,
    FILTRO_TODOS,
    MENSAGEM_VAZIO_ABAIXO,
    MENSAGEM_VAZIO_ACIMA,
    OPCOES_FILTRO,
    filtrar_por_linha,
    mensagem_vazio_filtro,
    normalizar_filtro,
    passa_filtro,
)


class TestPassaFiltro:
    def test_todos_exibe_positivo_negativo_e_zero(self):
        assert passa_filtro(2.0, FILTRO_TODOS) is True
        assert passa_filtro(-2.0, FILTRO_TODOS) is True
        assert passa_filtro(0.0, FILTRO_TODOS) is True

    def test_acima_exibe_apenas_positivo(self):
        assert passa_filtro(2.0, FILTRO_ACIMA) is True
        assert passa_filtro(-2.0, FILTRO_ACIMA) is False
        assert passa_filtro(0.0, FILTRO_ACIMA) is False

    def test_abaixo_exibe_apenas_negativo(self):
        assert passa_filtro(2.0, FILTRO_ABAIXO) is False
        assert passa_filtro(-2.0, FILTRO_ABAIXO) is True
        assert passa_filtro(0.0, FILTRO_ABAIXO) is False

    def test_filtro_desconhecido_age_como_todos(self):
        assert passa_filtro(2.0, "Outro") is True
        assert passa_filtro(-2.0, "Outro") is True


class TestNormalizarFiltro:
    def test_valores_validos_sao_mantidos(self):
        for opcao in OPCOES_FILTRO:
            assert normalizar_filtro(opcao) == opcao

    def test_ausente_ou_invalido_vira_todos(self):
        assert normalizar_filtro(None) == FILTRO_TODOS
        assert normalizar_filtro("") == FILTRO_TODOS
        assert normalizar_filtro("Outro") == FILTRO_TODOS


class TestMensagemVazioFiltro:
    def test_mensagens_direcionais(self):
        assert mensagem_vazio_filtro(FILTRO_ACIMA) == MENSAGEM_VAZIO_ACIMA
        assert mensagem_vazio_filtro(FILTRO_ABAIXO) == MENSAGEM_VAZIO_ABAIXO

    def test_todos_nao_tem_mensagem_direcional(self):
        assert mensagem_vazio_filtro(FILTRO_TODOS) == ""


class TestFiltrarPorLinha:
    def test_filtra_pares_por_sinal(self):
        itens = ["A", "B", "C"]
        valores = [2.0, -1.0, 0.0]
        assert filtrar_por_linha(itens, valores, FILTRO_ACIMA) == [("A", 2.0)]
        assert filtrar_por_linha(itens, valores, FILTRO_ABAIXO) == [("B", -1.0)]
        assert filtrar_por_linha(itens, valores, FILTRO_TODOS) == [
            ("A", 2.0),
            ("B", -1.0),
            ("C", 0.0),
        ]

    def test_filtro_invalido_age_como_todos(self):
        assert filtrar_por_linha(["A"], [1.0], "Outro") == [("A", 1.0)]
