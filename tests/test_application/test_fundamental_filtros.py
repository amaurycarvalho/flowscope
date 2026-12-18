"""Testes puros das regras do filtro global de Fundamentos."""

from decimal import Decimal

from flowscope.application.fundamental.filtros import (
    COLUNAS_FILTRO,
    CONECTOR_E,
    CONECTOR_OU,
    OP_CONTEM_LISTA,
    OP_CONTEM_TEXTO,
    OP_DIFERENTE,
    OP_IGUAL,
    OP_INICIA_COM_TEXTO,
    OP_MAIOR,
    OP_MAIOR_IGUAL,
    OP_MENOR,
    OP_MENOR_IGUAL,
    OP_NAO_CONTEM_LISTA,
    OP_NAO_CONTEM_TEXTO,
    OP_NAO_INICIA_COM_TEXTO,
    OP_REGEX,
    OPERADORES,
    FiltroFundamental,
    RegraFiltro,
    avaliar_operador,
    interpretar_numero,
    tickers_ativos,
)


def _filtro(*regras: RegraFiltro) -> FiltroFundamental:
    return FiltroFundamental(regras)


class TestModelo:
    def test_lista_de_colunas_tem_34_rotulos(self):
        assert len(COLUNAS_FILTRO) == 34
        assert COLUNAS_FILTRO[0] == "Ticker"
        assert "Dividend Yield" in COLUNAS_FILTRO

    def test_converte_regras_para_tupla_imutavel(self):
        filtro = FiltroFundamental(
            [RegraFiltro("Ticker", OP_IGUAL, "PETR4")]
        )
        assert isinstance(filtro.regras, tuple)
        assert filtro.vazio is False
        assert FiltroFundamental().vazio is True

    def test_tickers_ativos_sem_regras_preserva_watchlist(self):
        dados = {"PETR4": {}, "VALE3": {}}
        assert tickers_ativos(dados, ["VALE3", "PETR4"], None) == [
            "VALE3",
            "PETR4",
        ]


class TestInterpretarNumero:
    def test_interpreta_formatos_brasileiros(self):
        assert interpretar_numero("8,16%") == Decimal("8.16")
        assert interpretar_numero("R$ 2,94 bi") == Decimal("2940000000")
        assert interpretar_numero("R$ 150,00 mi") == Decimal("150000000")
        assert interpretar_numero("1.234") == Decimal("1234")
        assert interpretar_numero("12,25x") == Decimal("12.25")
        assert interpretar_numero("5,0d") == Decimal("5.0")
        assert interpretar_numero("2.94") == Decimal("2.94")

    def test_rejeita_na_e_texto(self):
        assert interpretar_numero("N/A") is None
        assert interpretar_numero("Petrobras") is None
        assert interpretar_numero("10/07/2026") is None
        assert interpretar_numero("") is None
        assert interpretar_numero(None) is None


class TestOperadoresBasicos:
    def test_igualdade_numerica_e_textual(self):
        assert avaliar_operador("8,16%", OP_MAIOR_IGUAL, "8") is True
        assert avaliar_operador("8,16%", OP_IGUAL, "8,16%") is True
        assert avaliar_operador("FII", OP_IGUAL, "fii") is True
        assert avaliar_operador("Papel", OP_DIFERENTE, "FII") is True

    def test_ordem_em_texto_nao_casa(self):
        assert avaliar_operador("Petrobras", OP_MAIOR, "Petrobras") is False
        assert avaliar_operador("R$ 2,94 bi", OP_MAIOR, "1 bi") is True

    def test_conteudo_lista_e_regex(self):
        assert avaliar_operador("Petrobras Energia", OP_CONTEM_TEXTO, "energia")
        assert not avaliar_operador(
            "Petrobras Energia", OP_NAO_CONTEM_TEXTO, "energia"
        )
        assert avaliar_operador("Papel", OP_CONTEM_LISTA, "FII, Papel")
        assert avaliar_operador("ETF", OP_NAO_CONTEM_LISTA, "FII, Papel")
        assert avaliar_operador("PETR4", OP_REGEX, "^PETR[34]$")

    def test_filtro_combina_regras(self):
        linha = ("PETR4", "Petrobras PN", "Papel", "Preferencial")
        regras = (
            RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_E),
            RegraFiltro("Tipo", OP_IGUAL, "Papel", CONECTOR_OU),
        )
        assert _filtro(*regras).regras == regras
        assert avaliar_operador(linha[0], OP_IGUAL, "PETR4")


class TestOperadoresCompletos:
    def test_ordem_numerica_com_sinais_e_unidades(self):
        assert avaliar_operador("R$ 2,94 bi", OP_MAIOR, "1 bi") is True
        assert avaliar_operador("R$ 2,94 bi", OP_MENOR, "3 bi") is True
        assert avaliar_operador("12,25x", OP_MAIOR_IGUAL, "12,25x") is True
        assert avaliar_operador("5,0d", OP_MAIOR, "4,9") is True
        assert avaliar_operador("8,16%", OP_MAIOR_IGUAL, "8") is True
        assert avaliar_operador("-2,00", OP_MENOR, "0") is True

    def test_na_nao_satisfaz_comparacao_numerica(self):
        assert avaliar_operador("N/A", OP_IGUAL, "8") is False
        assert avaliar_operador("N/A", OP_DIFERENTE, "8") is False
        assert avaliar_operador("N/A", OP_MAIOR, "8") is False
        assert avaliar_operador("N/A", OP_MENOR_IGUAL, "8") is False
        assert avaliar_operador("N/A", OP_IGUAL, "N/A") is True
        assert avaliar_operador("N/A", OP_DIFERENTE, "N/A") is False

    def test_conteudo_e_lista_ignoram_caixa(self):
        assert avaliar_operador("Petrobras Energia", OP_CONTEM_TEXTO, "ENERGIA")
        assert avaliar_operador("Petrobras Energia", OP_NAO_CONTEM_TEXTO, "VALE")
        assert avaliar_operador("Papel", OP_CONTEM_LISTA, "FII, papel")
        assert avaliar_operador("ETF", OP_NAO_CONTEM_LISTA, "FII, Papel")
        assert avaliar_operador("Papel", OP_NAO_CONTEM_LISTA, "FII, Papel") is False
        assert avaliar_operador("Papel", OP_CONTEM_LISTA, " , FII , ") is False

    def test_regex_invalida_nao_casa(self):
        assert avaliar_operador("PETR4", OP_REGEX, "[") is False
        assert avaliar_operador("PETR4", OP_REGEX, "petr") is True

    def test_inicia_e_nao_inicia_com_texto(self):
        assert OP_INICIA_COM_TEXTO in OPERADORES
        assert OP_NAO_INICIA_COM_TEXTO in OPERADORES
        assert len(OPERADORES) == 13
        assert avaliar_operador(
            "Petrobras Energia", OP_INICIA_COM_TEXTO, "petro"
        ) is True
        assert avaliar_operador(
            "Petrobras Energia", OP_INICIA_COM_TEXTO, "energia"
        ) is False
        assert avaliar_operador(
            "Petrobras Energia", OP_NAO_INICIA_COM_TEXTO, "vale"
        ) is True
        assert avaliar_operador(
            "Petrobras Energia", OP_NAO_INICIA_COM_TEXTO, "PETRO"
        ) is False


class TestValidacao:
    def test_filtro_vazio_e_valido(self):
        from flowscope.application.fundamental.filtros import validar_filtro

        assert validar_filtro(None) == []
        assert validar_filtro(FiltroFundamental()) == []

    def test_regra_incompleta_e_regex_invalida_geram_erros(self):
        from flowscope.application.fundamental.filtros import validar_filtro

        filtro = FiltroFundamental(
            [
                RegraFiltro("", OP_IGUAL, ""),
                RegraFiltro("Ticker", OP_REGEX, "["),
                RegraFiltro("Coluna inexistente", OP_IGUAL, "x"),
                RegraFiltro("Ticker", "operador", "x"),
            ]
        )
        erros = validar_filtro(filtro)
        assert len(erros) >= 5
        assert any("coluna" in erro for erro in erros)
        assert any("operador" in erro for erro in erros)
        assert any("valor" in erro for erro in erros)
        assert any("expressão regular" in erro for erro in erros)

    def test_conector_da_primeira_regra_e_ignorado(self):
        from flowscope.application.fundamental.filtros import validar_filtro

        filtro = FiltroFundamental(
            [
                RegraFiltro("Ticker", OP_IGUAL, "PETR4", "X"),
                RegraFiltro("Tipo", OP_IGUAL, "Papel", CONECTOR_OU),
            ]
        )
        assert validar_filtro(filtro) == []

    def test_conector_invalido_apos_primeira_regra_gera_erro(self):
        from flowscope.application.fundamental.filtros import validar_filtro

        filtro = FiltroFundamental(
            [
                RegraFiltro("Ticker", OP_IGUAL, "PETR4"),
                RegraFiltro("Tipo", OP_IGUAL, "Papel", "E_OU"),
            ]
        )
        assert any("conector" in erro for erro in validar_filtro(filtro))


class TestFiltragemDeDados:
    def test_preserva_ordem_e_nao_muta_linhas(self):
        from flowscope.application.fundamental.filtros import filtrar_linhas

        linhas = [("PETR4", "Petrobras"), ("VALE3", "Vale"), ("ITUB4", "Itaú")]
        copia = list(linhas)
        filtro = _filtro(RegraFiltro("Ticker", OP_REGEX, "^(VALE3|PETR4)$"))
        resultado = filtrar_linhas(linhas, filtro)
        assert resultado == [("PETR4", "Petrobras"), ("VALE3", "Vale")]
        assert linhas == copia

    def test_filtra_dados_sem_mutar_origem(self):
        from flowscope.application.fundamental.filtros import filtrar_dados

        dados = {"PETR4": {"x": 1}, "HGLG11": {"x": 2}, "VALE3": {"x": 3}}
        original = dict(dados)
        filtro = _filtro(RegraFiltro("Tipo", OP_IGUAL, "FII"))
        resultado = filtrar_dados(dados, filtro)
        assert list(resultado) == ["HGLG11"]
        assert dados == original
        assert filtrar_dados(dados, FiltroFundamental()) == dados
        assert filtrar_dados(dados, FiltroFundamental()) is not dados

    def test_tickers_ativos_respeita_watchlist_e_ausentes(self):
        dados = {"PETR4": {}, "HGLG11": {}, "VALE3": {}}
        filtro = _filtro(RegraFiltro("Tipo", OP_IGUAL, "FII"))
        assert tickers_ativos(
            dados, ["PETR4", "HGLG11", "VALE3", "XXXX"], filtro
        ) == ["HGLG11"]
        assert tickers_ativos(dados, ["XXXX"], filtro) == []

    def test_regra_com_coluna_inexistente_nao_casa(self):
        from flowscope.application.fundamental.filtros import linha_satisfaz_filtro

        filtro = _filtro(RegraFiltro("Inexistente", OP_IGUAL, "x"))
        assert linha_satisfaz_filtro(("PETR4",), filtro) is False


class TestCombinacaoSequencial:
    _LINHA = ("PETR4", "Petrobras", "Papel", "Preferencial")

    def _resultado(self, regras: list[RegraFiltro]) -> bool:
        from flowscope.application.fundamental.filtros import linha_satisfaz_filtro

        return linha_satisfaz_filtro(
            self._LINHA, FiltroFundamental(regras)
        )

    def test_e_seguido_de_ou_avalia_da_esquerda_para_direita(self):
        r1 = RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_E)
        r2 = RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)
        r3 = RegraFiltro("Nome", OP_CONTEM_TEXTO, "Petro", CONECTOR_OU)
        assert self._resultado([r1, r2, r3]) is True

    def test_ou_seguido_de_e_avalia_da_esquerda_para_direita(self):
        r1 = RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_E)
        r2 = RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_OU)
        r3 = RegraFiltro("Nome", OP_IGUAL, "Vale", CONECTOR_E)
        assert self._resultado([r1, r2, r3]) is False

    def test_conector_da_primeira_regra_e_ignorado(self):
        r1 = RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_OU)
        r2 = RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)
        assert self._resultado([r1, r2]) is False
        r2_ou = RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_OU)
        assert self._resultado([r1, r2_ou]) is True

    def test_linha_sem_regras_satisfaz(self):
        from flowscope.application.fundamental.filtros import linha_satisfaz_filtro

        assert linha_satisfaz_filtro(self._LINHA, FiltroFundamental()) is True
