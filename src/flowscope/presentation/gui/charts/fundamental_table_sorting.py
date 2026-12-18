"""Estado e aplicação da ordenação da tabela fundamentalista.

Mantém a coluna e a direção ativas, aplica a ordenação pura às linhas exibidas
e sincroniza os dois ``Treeview`` da tabela com o indicador visual de direção.
"""

from tkinter import ttk

from flowscope.application.fundamental.linhas import _COLUNAS
from flowscope.application.fundamental.ordenacao import ordenar_tickers


class OrdenadorTabelaFundamental:
    """Ordena as linhas e atualiza os dois painéis da tabela de Fundamentos."""

    def __init__(
        self: "OrdenadorTabelaFundamental",
        tree_fixo: ttk.Treeview,
        tree_rolavel: ttk.Treeview,
        colunas_fixas: frozenset[str],
    ) -> None:
        """Guarda as árvores e o conjunto de colunas congeladas."""
        self._tree_fixo = tree_fixo
        self._tree_rolavel = tree_rolavel
        self._colunas_fixas = colunas_fixas
        self._coluna: str | None = None
        self._decrescente = False
        self._linhas: list[tuple[str, ...]] = []

    def preparar(
        self: "OrdenadorTabelaFundamental",
        linhas: list[tuple[str, ...]],
    ) -> list[tuple[str, ...]]:
        """Aplica a ordenação ativa, guarda e devolve as linhas."""
        ordenadas = self._ordenar(linhas)
        self._linhas = ordenadas
        return ordenadas

    def ordenar_por(
        self: "OrdenadorTabelaFundamental", coluna_id: str
    ) -> None:
        """Alterna a direção na mesma coluna e inicia crescente em outra."""
        if self._coluna == coluna_id:
            self._decrescente = not self._decrescente
        else:
            self._coluna = coluna_id
            self._decrescente = False
        self._linhas = self._ordenar(self._linhas)
        self._mover_arvores()
        self._atualizar_indicadores()

    def _ordenar(
        self: "OrdenadorTabelaFundamental",
        linhas: list[tuple[str, ...]],
    ) -> list[tuple[str, ...]]:
        """Ordena as linhas pela coluna ativa, se houver."""
        if self._coluna is None or not linhas:
            return linhas
        por_ticker = {linha[0]: linha for linha in linhas}
        ordem = ordenar_tickers(
            linhas,
            self._coluna,
            decrescente=self._decrescente,
        )
        return [por_ticker[ticker] for ticker in ordem]

    def _mover_arvores(
        self: "OrdenadorTabelaFundamental",
    ) -> None:
        """Move os itens dos dois ``Treeview`` para a ordem corrente."""
        ordem = [linha[0] for linha in self._linhas]
        for tree in (self._tree_fixo, self._tree_rolavel):
            for posicao, ticker in enumerate(ordem):
                if tree.exists(ticker):
                    tree.move(ticker, "", posicao)

    def _atualizar_indicadores(
        self: "OrdenadorTabelaFundamental",
    ) -> None:
        """Exibe o indicador ▲/▼ apenas no título da coluna ativa."""
        for coluna_id, cabecalho in _COLUNAS:
            texto = cabecalho
            if coluna_id == self._coluna:
                indicador = "▼" if self._decrescente else "▲"
                texto = f"{cabecalho} {indicador}"
            tree = (
                self._tree_fixo
                if coluna_id in self._colunas_fixas
                else self._tree_rolavel
            )
            tree.heading(coluna_id, text=texto)
