"""Testes headless da lógica de formulário do filtro de Fundamentos."""

from flowscope.application.fundamental.filtros import (
    CONECTOR_E,
    CONECTOR_OU,
    OP_IGUAL,
    OP_INICIA_COM_TEXTO,
    OP_NAO_INICIA_COM_TEXTO,
    OP_REGEX,
    OPERADORES,
    FiltroFundamental,
    RegraFiltro,
)
from flowscope.presentation.gui.charts.fundamental_filter_dialog import (
    FormularioFiltroFundamental,
)


class TestFormularioFiltroFundamental:
    def test_inicia_com_regra_em_branco_quando_sem_filtro(self):
        form = FormularioFiltroFundamental()
        assert len(form.linhas) == 1
        assert form.linhas[0].coluna == ""
        assert form.linhas[0].conector == CONECTOR_E

    def test_carrega_regras_aplicadas_e_ignora_conector_da_primeira(self):
        filtro = FiltroFundamental(
            [
                RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_OU),
                RegraFiltro("Tipo", OP_IGUAL, "Papel", CONECTOR_OU),
            ]
        )
        form = FormularioFiltroFundamental(filtro)
        assert len(form.linhas) == 2
        assert form.linhas[0].conector == CONECTOR_E
        assert form.linhas[1].conector == CONECTOR_OU
        assert form.filtro() == FiltroFundamental(
            [
                RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_E),
                RegraFiltro("Tipo", OP_IGUAL, "Papel", CONECTOR_OU),
            ]
        )

    def test_adicionar_remover_e_limpar(self):
        form = FormularioFiltroFundamental()
        assert form.adicionar_regra() == 1
        assert len(form.linhas) == 2
        form.remover_regra(0)
        assert len(form.linhas) == 1
        form.remover_regra(99)
        assert len(form.linhas) == 1
        form.limpar()
        assert form.linhas == []
        assert form.filtro() == FiltroFundamental()
        assert form.validar() == []

    def test_definir_regra_e_validar(self):
        form = FormularioFiltroFundamental()
        form.definir_regra(
            0,
            coluna="Ticker",
            operador=OP_IGUAL,
            valor="PETR4",
            conector=CONECTOR_OU,
        )
        form.definir_regra(
            0,
            coluna="Ticker",
            operador=OP_IGUAL,
            valor="PETR4",
            conector=CONECTOR_E,
        )
        assert form.linhas[0].conector == CONECTOR_E
        assert form.validar() == []
        form.definir_regra(0, coluna="", operador="", valor="")
        assert form.validar()

    def test_regex_invalida_bloqueia_aplicacao(self):
        form = FormularioFiltroFundamental()
        form.definir_regra(
            0, coluna="Ticker", operador=OP_REGEX, valor="["
        )
        assert form.aplicar() is None
        assert any("expressão regular" in err for err in form.validar())

    def test_operadores_de_inicio_de_texto_disponiveis_e_validos(self):
        assert OP_INICIA_COM_TEXTO in OPERADORES
        assert OP_NAO_INICIA_COM_TEXTO in OPERADORES
        form = FormularioFiltroFundamental()
        form.definir_regra(
            0, coluna="Nome", operador=OP_INICIA_COM_TEXTO, valor="Petro"
        )
        assert form.validar() == []
        form.definir_regra(0, operador=OP_NAO_INICIA_COM_TEXTO)
        assert form.validar() == []

    def test_aplicar_devolve_filtro_valido_e_vazio_remove_filtro(self):
        form = FormularioFiltroFundamental(
            FiltroFundamental(
                [RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)]
            )
        )
        assert form.aplicar() == FiltroFundamental(
            [RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)]
        )
        form.limpar()
        assert form.aplicar() == FiltroFundamental()


class TestIntegracaoDialogoHost:
    def test_abrir_restaura_filtro_vigente_e_liga_callback(self, monkeypatch):
        from flowscope.presentation.gui import app_filter_actions

        class _DialogFake:
            def __init__(
                self,
                parent,
                *,
                filtro_inicial,
                on_apply,
                colunas_visiveis=None,
                on_apply_colunas=None,
            ):
                self.parent = parent
                self.filtro_inicial = filtro_inicial
                self.on_apply = on_apply
                self.colunas_visiveis = colunas_visiveis
                self.on_apply_colunas = on_apply_colunas

        monkeypatch.setattr(
            app_filter_actions, "FundamentalFilterDialog", _DialogFake
        )
        host = app_filter_actions.FilterActionsMixin()
        host._aplicar_filtro_fundamental = lambda filtro: None
        filtro = FiltroFundamental(
            [RegraFiltro("Tipo", OP_IGUAL, "FII", CONECTOR_E)]
        )
        host._filtro_fundamental = filtro

        dialogo = host._abrir_filtro_fundamentos()

        assert dialogo.parent is host
        assert dialogo.filtro_inicial == filtro
        assert callable(dialogo.on_apply)
        assert callable(dialogo.on_apply_colunas)
        assert "ticker" in dialogo.colunas_visiveis
        assert "nome" in dialogo.colunas_visiveis

    def test_abrir_sem_filtro_usa_filtro_vazio(self, monkeypatch):
        from flowscope.presentation.gui import app_filter_actions

        capturado: list[FiltroFundamental] = []

        class _DialogFake:
            def __init__(
                self,
                parent,
                *,
                filtro_inicial,
                on_apply,
                colunas_visiveis=None,
                on_apply_colunas=None,
            ):
                capturado.append(filtro_inicial)

        monkeypatch.setattr(
            app_filter_actions, "FundamentalFilterDialog", _DialogFake
        )
        host = app_filter_actions.FilterActionsMixin()
        host._abrir_filtro_fundamentos()
        assert capturado == [FiltroFundamental()]

    def test_aplicar_armazena_filtro_e_dispara_atualizacao_global(self):
        from flowscope.presentation.gui import app_filter_actions

        host = app_filter_actions.FilterActionsMixin()
        chamadas: list[bool] = []
        host._atualizar_filtro_global = lambda: chamadas.append(True)
        filtro = FiltroFundamental(
            [RegraFiltro("Ticker", OP_IGUAL, "PETR4", CONECTOR_E)]
        )

        host._aplicar_filtro_fundamental(filtro)

        assert host._filtro_fundamental == filtro
        assert chamadas == [True]
