"""Diálogo modal de configuração do filtro global de Fundamentos."""

import tkinter as tk
from collections.abc import Callable, Iterable, Sequence
from tkinter import ttk

from flowscope.application.fundamental.colunas import COLUNAS_SELECIONAVEIS
from flowscope.application.fundamental.filtros import (
    COLUNAS_FILTRO,
    CONECTOR_E,
    CONECTORES,
    OPERADORES,
    FiltroFundamental,
    RegraFiltro,
)
from flowscope.presentation.gui.charts.fundamental_filter_form import (
    FormularioFiltroFundamental,
)
from flowscope.presentation.gui.widgets.tooltip import ToolTip

_TITULO = "Filtrar Fundamentos"
_MENSAGEM_INSTRUCAO = (
    "Regras sobre as colunas exibidas de Fundamentos; avaliação sequencial "
    "de cima para baixo."
)


class FundamentalFilterDialog(tk.Toplevel):
    """Diálogo modal para configurar regras do filtro de Fundamentos."""

    def __init__(
        self: "FundamentalFilterDialog",
        parent: tk.Misc,
        *,
        filtro_inicial: FiltroFundamental | None = None,
        on_apply: Callable[[FiltroFundamental], None] | None = None,
        colunas_disponiveis: Sequence[tuple[str, str]] | None = None,
        colunas_visiveis: Iterable[str] | None = None,
        on_apply_colunas: Callable[[frozenset[str]], None] | None = None,
    ) -> None:
        """Constrói o diálogo modal com regras e seleção de colunas."""
        super().__init__(parent)
        self.title(_TITULO)
        self._on_apply = on_apply
        self._on_apply_colunas = on_apply_colunas
        self._form = FormularioFiltroFundamental(filtro_inicial)
        self._colunas_disponiveis = tuple(
            colunas_disponiveis
            if colunas_disponiveis is not None
            else COLUNAS_SELECIONAVEIS
        )
        self._colunas_visiveis_iniciais = self._normalizar_visiveis(
            colunas_visiveis
        )
        self._colunas_vars: dict[str, tk.BooleanVar] = {}
        self._row_widgets: list[dict[str, object]] = []
        self._status_var = tk.StringVar(value="")
        self._build()
        self._render_rows()
        self._aplicar_modal(parent)

    def _normalizar_visiveis(
        self: "FundamentalFilterDialog", colunas: Iterable[str] | None
    ) -> frozenset[str]:
        """Resolve as colunas inicialmente marcadas no seletor."""
        ids = {coluna_id for coluna_id, _ in self._colunas_disponiveis}
        if colunas is None:
            return frozenset(ids)
        return frozenset(colunas) & ids

    def _aplicar_modal(
        self: "FundamentalFilterDialog", parent: tk.Misc
    ) -> None:
        """Torna o diálogo modal, não redimensionável e com foco inicial."""
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.focus_set()

    def _build(self: "FundamentalFilterDialog") -> None:
        """Constrói o cabeçalho, a área de regras e os botões."""
        corpo = ttk.Frame(self, padding=10)
        corpo.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            corpo, text=_MENSAGEM_INSTRUCAO, wraplength=540
        ).pack(anchor=tk.W, pady=(0, 8))
        self._rows_frame = ttk.Frame(corpo)
        self._rows_frame.pack(fill=tk.BOTH, expand=True)
        self._construir_seletor_colunas(corpo)
        ttk.Label(
            corpo,
            textvariable=self._status_var,
            foreground="red",
            wraplength=540,
        ).pack(anchor=tk.W, pady=(6, 0))
        self._construir_botoes(corpo)
        self._registrar_tooltips_botoes()

    def _construir_seletor_colunas(
        self: "FundamentalFilterDialog", corpo: ttk.Frame
    ) -> None:
        """Constrói a lista rolável de colunas visíveis na tabela."""
        ttk.Label(
            corpo,
            text=(
                "Colunas visíveis (Ticker e Nome sempre visíveis); "
                "colunas com N/A em todas as linhas ficam ocultas por padrão."
            ),
            wraplength=540,
        ).pack(anchor=tk.W, pady=(10, 2))
        container = ttk.Frame(corpo)
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(
            container, height=180, highlightthickness=0, borderwidth=0
        )
        scrollbar = ttk.Scrollbar(
            container, orient="vertical", command=canvas.yview
        )
        self._colunas_frame = ttk.Frame(canvas)
        self._colunas_frame.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window(
            (0, 0), window=self._colunas_frame, anchor="nw"
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._colunas_frame.columnconfigure(0, weight=1)
        self._colunas_frame.columnconfigure(1, weight=1)
        for indice, (coluna_id, rotulo) in enumerate(
            self._colunas_disponiveis
        ):
            var = tk.BooleanVar(
                value=coluna_id in self._colunas_visiveis_iniciais
            )
            self._colunas_vars[coluna_id] = var
            check = ttk.Checkbutton(
                self._colunas_frame, text=rotulo, variable=var
            )
            check.grid(
                row=indice // 2,
                column=indice % 2,
                sticky=tk.W,
                padx=(0, 12),
                pady=1,
            )

    def _selecao_colunas(
        self: "FundamentalFilterDialog",
    ) -> frozenset[str]:
        """Retorna os ids das colunas marcadas no seletor."""
        return frozenset(
            coluna_id
            for coluna_id, var in self._colunas_vars.items()
            if var.get()
        )

    def _construir_botoes(
        self: "FundamentalFilterDialog", corpo: ttk.Frame
    ) -> None:
        """Empacota os botões de comando do diálogo."""
        botoes = ttk.Frame(corpo)
        botoes.pack(fill=tk.X, pady=(8, 0))
        self._btn_add = ttk.Button(
            botoes, text="Adicionar regra", command=self._adicionar_regra
        )
        self._btn_add.pack(side=tk.LEFT, padx=2)
        self._btn_clear = ttk.Button(
            botoes, text="Limpar", command=self._limpar
        )
        self._btn_clear.pack(side=tk.LEFT, padx=2)
        self._btn_apply = ttk.Button(
            botoes, text="Aplicar", command=self._aplicar
        )
        self._btn_apply.pack(side=tk.RIGHT, padx=2)
        self._btn_cancel = ttk.Button(
            botoes, text="Cancelar", command=self._cancelar
        )
        self._btn_cancel.pack(side=tk.RIGHT, padx=2)

    def _registrar_tooltips_botoes(
        self: "FundamentalFilterDialog",
    ) -> None:
        """Associa tooltips aos botões de comando do diálogo."""
        ToolTip(self._btn_add, "Adicionar uma nova regra de filtro")
        ToolTip(self._btn_clear, "Limpar o formulário sem alterar o filtro vigente")
        ToolTip(self._btn_cancel, "Descartar alterações e fechar o diálogo")
        ToolTip(self._btn_apply, "Validar e aplicar o filtro global")

    def _render_rows(self: "FundamentalFilterDialog") -> None:
        """Recria as linhas visuais a partir do formulário puro."""
        for filho in self._rows_frame.winfo_children():
            filho.destroy()
        self._row_widgets = [
            self._criar_linha(indice, regra)
            for indice, regra in enumerate(self._form.linhas)
        ]

    def _criar_linha(
        self: "FundamentalFilterDialog",
        indice: int,
        regra: RegraFiltro,
    ) -> dict[str, object]:
        """Cria os controles de uma linha de regra."""
        linha = ttk.Frame(self._rows_frame)
        linha.pack(fill=tk.X, pady=2)
        vars_linha = self._variaveis_linha(indice, regra)
        widgets = self._widgets_linha(linha, indice, vars_linha)
        self._registrar_tooltips_linha(widgets)
        vars_linha["frame"] = linha
        vars_linha.update(widgets)
        return vars_linha

    def _variaveis_linha(
        self: "FundamentalFilterDialog",
        indice: int,
        regra: RegraFiltro,
    ) -> dict[str, object]:
        """Cria as variáveis Tk ligadas aos controles da regra."""
        conector = CONECTOR_E if indice == 0 else (regra.conector or CONECTOR_E)
        return {
            "conector_var": tk.StringVar(value=conector),
            "coluna_var": tk.StringVar(value=regra.coluna),
            "operador_var": tk.StringVar(value=regra.operador),
            "valor_var": tk.StringVar(value=regra.valor),
        }

    def _widgets_linha(
        self: "FundamentalFilterDialog",
        linha: ttk.Frame,
        indice: int,
        vars_linha: dict[str, object],
    ) -> dict[str, object]:
        """Instancia e empacota os controles de uma linha."""
        widgets = {
            "conector": self._combo_linha(
                linha,
                vars_linha["conector_var"],
                list(CONECTORES),
                3,
                "disabled" if indice == 0 else "readonly",
            ),
            "coluna": self._combo_linha(
                linha,
                vars_linha["coluna_var"],
                list(COLUNAS_FILTRO),
                24,
                "readonly",
            ),
            "operador": self._combo_linha(
                linha,
                vars_linha["operador_var"],
                list(OPERADORES),
                18,
                "readonly",
            ),
        }
        widgets["valor"] = ttk.Entry(
            linha, textvariable=vars_linha["valor_var"], width=18
        )
        widgets["valor"].pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        widgets["remover"] = ttk.Button(
            linha,
            text="Remover",
            command=lambda i=indice: self._remover_regra(i),
        )
        widgets["remover"].pack(side=tk.LEFT, padx=2)
        return widgets

    @staticmethod
    def _combo_linha(
        linha: ttk.Frame,
        variavel: object,
        valores: list[str],
        largura: int,
        estado: str,
    ) -> ttk.Combobox:
        """Cria e empacota um combobox somente-leitura ou desabilitado."""
        combo = ttk.Combobox(
            linha,
            textvariable=variavel,
            values=valores,
            state=estado,
            width=largura,
        )
        combo.pack(side=tk.LEFT, padx=2)
        return combo

    def _registrar_tooltips_linha(
        self: "FundamentalFilterDialog", widgets: dict[str, object]
    ) -> None:
        """Associa tooltips aos controles sem rótulo textual da linha."""
        ToolTip(widgets["conector"], "Conector lógico entre regras")
        ToolTip(widgets["coluna"], "Coluna de Fundamentos usada na regra")
        ToolTip(widgets["operador"], "Operador de comparação da regra")
        ToolTip(widgets["valor"], "Valor a comparar com o texto exibido na célula")
        ToolTip(widgets["remover"], "Remover esta regra")

    def _sincronizar_formulario(
        self: "FundamentalFilterDialog",
    ) -> None:
        """Copia os valores atuais dos widgets para o formulário puro."""
        for indice, linha in enumerate(self._row_widgets):
            self._form.definir_regra(
                indice,
                coluna=str(linha["coluna_var"].get()),
                operador=str(linha["operador_var"].get()),
                valor=str(linha["valor_var"].get()),
                conector=str(linha["conector_var"].get()),
            )

    def _adicionar_regra(self: "FundamentalFilterDialog") -> None:
        """Adiciona uma linha em branco ao formulário."""
        self._sincronizar_formulario()
        self._status_var.set("")
        self._form.adicionar_regra()
        self._render_rows()

    def _remover_regra(
        self: "FundamentalFilterDialog", indice: int
    ) -> None:
        """Remove a regra do índice informado."""
        self._sincronizar_formulario()
        self._status_var.set("")
        self._form.remover_regra(indice)
        self._render_rows()

    def _limpar(self: "FundamentalFilterDialog") -> None:
        """Limpa apenas o formulário, sem alterar o filtro vigente."""
        self._form.limpar()
        self._status_var.set("")
        self._render_rows()

    def _cancelar(self: "FundamentalFilterDialog") -> None:
        """Fecha o diálogo descartando alterações."""
        self.destroy()

    def _aplicar(self: "FundamentalFilterDialog") -> None:
        """Valida e aplica o filtro, ou exibe a validação no diálogo."""
        self._sincronizar_formulario()
        erros = self._form.validar()
        if erros:
            self._status_var.set(" ".join(erros))
            return
        filtro = self._form.filtro()
        if self._on_apply_colunas is not None:
            self._on_apply_colunas(self._selecao_colunas())
        if self._on_apply is not None:
            self._on_apply(filtro)
        self.destroy()
