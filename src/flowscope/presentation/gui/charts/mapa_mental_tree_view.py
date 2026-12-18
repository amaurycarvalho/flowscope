"""Treeview única do mapa mental, com raiz no ticker, tags e detalhes."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable
from tkinter import font as tkfont
from tkinter import ttk

from flowscope.domain.mapa_mental import NoMapa
from flowscope.presentation.gui.widgets.mousewheel import vincular_roda
from flowscope.presentation.gui.widgets.readonly_text import ReadonlyText

TEXTO_SEM_MAPA = (
    "Nenhum mapa mental gerado para este ticker. Com a IA configurada, "
    "clique em \"Atualizar mapa\" para gerar o mapa a partir dos documentos "
    "e notícias em cache do ticker."
)

TEXTO_DETALHE_VAZIO = (
    "Selecione um nó da árvore para visualizar o conteúdo completo."
)

_TAGS_VISUAIS = (
    "fato_documentado",
    "declaracao",
    "interpretacao",
    "inferencia",
    "hipotese",
    "expectativa",
    "nao_confirmado",
    "risco",
    "oportunidade",
    "alta-materialidade",
)

_INDENTACAO_PX = 20
_MARGEM_PX = 48
_LARGURA_MINIMA = 240


def calcular_largura_arvore(
    itens: Iterable[tuple[str, int]],
    medir: Callable[[str], int],
    *,
    indentacao: int = _INDENTACAO_PX,
    margem: int = _MARGEM_PX,
    minimo: int = _LARGURA_MINIMA,
) -> int:
    """Retorna a largura necessária da coluna para exibir os textos."""
    larguras = [
        medir(texto) + indentacao * profundidade + margem
        for texto, profundidade in itens
        if texto
    ]
    return max([minimo, *larguras])


class MapaMentalTreeView:
    """Treeview do mapa mental com painel de detalhes com quebra de linha."""

    def __init__(self: MapaMentalTreeView, parent: tk.Misc) -> None:
        """Monta árvore, rolagens, painel de detalhes e tags visuais."""
        self.frame = tk.Frame(parent)
        self.frame.grid_rowconfigure(0, weight=1)
        self.frame.grid_columnconfigure(0, weight=1)
        self._content = tk.PanedWindow(
            self.frame,
            orient=tk.HORIZONTAL,
            sashrelief=tk.RAISED,
            sashwidth=6,
        )
        self._content.grid(row=0, column=0, sticky="nsew")
        self._tree_frame = tk.Frame(self._content)
        self._tree_frame.grid_rowconfigure(0, weight=1)
        self._tree_frame.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(
            self._tree_frame, show="tree", selectmode="browse"
        )
        self._vsb = ttk.Scrollbar(
            self._tree_frame, orient=tk.VERTICAL, command=self.tree.yview
        )
        self._hsb = ttk.Scrollbar(
            self._tree_frame, orient=tk.HORIZONTAL, command=self.tree.xview
        )
        self.tree.configure(
            yscrollcommand=self._vsb.set,
            xscrollcommand=self._hsb.set,
        )
        self.tree.grid(row=0, column=0, sticky="nsew")
        self._vsb.grid(row=0, column=1, sticky="ns")
        self._hsb.grid(row=1, column=0, sticky="ew")
        self._content.add(self._tree_frame, stretch="always")
        self._content.add(self._build_detalhe(), stretch="always")
        self._content.pack(fill=tk.BOTH, expand=True)
        self._itens_largura: list[tuple[str, int]] = []
        self._detalhes: dict[str, str] = {}
        self._fonte: object | None = None
        self._configurar_tags()
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        vincular_roda(self.tree, self.tree)
        self._mostrar_detalhe("")

    def _build_detalhe(self: MapaMentalTreeView) -> tk.Frame:
        """Constrói a caixa somente-leitura com word-wrap dos detalhes."""
        quadro = tk.Frame(self._content)
        self._detalhe = ReadonlyText(
            quadro, wrap=tk.WORD, padx=8, pady=8, height=12
        )
        detalhe_scrollbar = ttk.Scrollbar(
            quadro, orient=tk.VERTICAL, command=self._detalhe.yview
        )
        self._detalhe.configure(
            yscrollcommand=detalhe_scrollbar.set
        )
        detalhe_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._detalhe.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vincular_roda(self._detalhe, self._detalhe)
        return quadro

    def _configurar_tags(self: MapaMentalTreeView) -> None:
        """Configura cores das classificações, riscos e oportunidades."""
        cores = {
            "fato_documentado": "#1f4e79",
            "declaracao": "#5b6c7d",
            "interpretacao": "#6b3fa0",
            "inferencia": "#8e44ad",
            "hipotese": "#b9770e",
            "expectativa": "#117a65",
            "nao_confirmado": "#7f8c8d",
            "risco": "#b00020",
            "oportunidade": "#1e7d32",
            "alta-materialidade": "#000000",
        }
        for tag in _TAGS_VISUAIS:
            self.tree.tag_configure(tag, foreground=cores[tag])
        self.tree.tag_configure("orientacao", foreground="gray")
        self.tree.tag_configure("raiz", font=("TkDefaultFont", 10, "bold"))

    def _medir_texto(self: MapaMentalTreeView, texto: str) -> int:
        """Mede a largura em pixels do texto, com fallback aproximado."""
        try:
            fonte = self._fonte
            if fonte is None:
                fonte = tkfont.Font(font=self.tree.cget("font"))
                self._fonte = fonte
            return int(fonte.measure(texto))  # type: ignore[attr-defined]
        except Exception:
            return len(texto) * 7

    def _registrar_largura(
        self: MapaMentalTreeView, texto: str, profundidade: int
    ) -> None:
        """Registra texto e profundidade para dimensionar a coluna."""
        if not hasattr(self, "_itens_largura"):
            self._itens_largura = []
        self._itens_largura.append((texto, profundidade))

    def _aplicar_largura(self: MapaMentalTreeView) -> None:
        """Ajusta a coluna ``#0`` ao maior rótulo para a rolagem horizontal."""
        largura = calcular_largura_arvore(
            self._itens_largura, self._medir_texto
        )
        try:
            self.tree.column(
                "#0", width=largura, minwidth=largura, stretch=True
            )
        except (AttributeError, tk.TclError):
            pass

    def _registrar_detalhe(
        self: MapaMentalTreeView, iid: str, detalhe: str
    ) -> None:
        """Associa o texto completo de um nó ao seu iid."""
        if not hasattr(self, "_detalhes"):
            self._detalhes = {}
        if detalhe:
            self._detalhes[iid] = detalhe

    def _mostrar_detalhe(self: MapaMentalTreeView, texto: str) -> None:
        """Exibe o texto completo no painel de detalhes somente-leitura."""
        detalhe = getattr(self, "_detalhe", None)
        if detalhe is None:
            return
        try:
            detalhe.delete("1.0", "end")
            detalhe.insert("1.0", texto or TEXTO_DETALHE_VAZIO)
            detalhe.see("1.0")
        except (AttributeError, tk.TclError):
            pass

    def texto_detalhe(self: MapaMentalTreeView) -> str:
        """Retorna o conteúdo atual do painel de detalhes."""
        detalhe = getattr(self, "_detalhe", None)
        if detalhe is None:
            return ""
        try:
            return str(detalhe.get("1.0", "end-1c"))
        except (AttributeError, tk.TclError):
            return ""

    def _on_select(
        self: MapaMentalTreeView, event: tk.Event | None = None
    ) -> None:
        """Atualiza o painel de detalhes ao selecionar um nó."""
        del event
        try:
            selecao = self.tree.selection()
        except (AttributeError, tk.TclError):
            selecao = ()
        if not selecao:
            self._mostrar_detalhe("")
            return
        detalhe = getattr(self, "_detalhes", {}).get(selecao[0], "")
        self._mostrar_detalhe(detalhe)

    def popular(
        self: MapaMentalTreeView,
        raiz: NoMapa | None,
        ticker: str | None,
        texto_vazio: str = TEXTO_SEM_MAPA,
    ) -> None:
        """Preenche a treeview com o mapa ou com a orientação de estado vazio."""
        self.limpar()
        if ticker is None:
            self._inserir_simples("", "root", "Mapa Mental", ("raiz",), True)
            self._inserir_simples(
                "root", "aviso", "Selecione um ticker.", ("orientacao",), False
            )
            self._aplicar_largura()
            return
        self._inserir_simples("", "root", ticker, ("raiz",), True)
        if raiz is None:
            self._inserir_simples(
                "root", "orientacao", texto_vazio, ("orientacao",), False
            )
            self._aplicar_largura()
            return
        self._registrar_detalhe("root", raiz.detalhe)
        for filho in raiz.filhos:
            self._inserir("root", filho, aberto=False, profundidade=1)
        self._aplicar_largura()

    def _inserir_simples(
        self: MapaMentalTreeView,
        pai: str,
        iid: str,
        texto: str,
        tags: tuple[str, ...],
        aberto: bool,
    ) -> None:
        """Insere um nó de raiz/orientação e registra sua largura."""
        self.tree.insert(
            pai, "end", iid=iid, text=texto, open=aberto, tags=tags
        )
        self._registrar_largura(texto, 0 if not pai else 1)

    def _inserir(
        self: MapaMentalTreeView,
        pai: str,
        no: NoMapa,
        *,
        aberto: bool = False,
        profundidade: int = 1,
    ) -> str:
        """Insere recursivamente um nó derivado do mapa."""
        iid = self.tree.insert(
            pai,
            "end",
            text=no.rotulo,
            open=aberto and bool(no.filhos),
            tags=no.tags,
        )
        self._registrar_largura(no.rotulo, profundidade)
        self._registrar_detalhe(iid, no.detalhe)
        for filho in no.filhos:
            self._inserir(
                iid, filho, aberto=False, profundidade=profundidade + 1
            )
        return iid

    def limpar(self: MapaMentalTreeView) -> None:
        """Remove todos os itens da treeview e limpa os detalhes."""
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        self._itens_largura = []
        self._detalhes = {}
        self._mostrar_detalhe("")

    def expandir_tudo(self: MapaMentalTreeView) -> None:
        """Abre todos os nós com filhos."""
        self._expandir("")

    def _expandir(self: MapaMentalTreeView, pai: str) -> None:
        """Abre recursivamente os nós filhos."""
        for iid in self.tree.get_children(pai):
            if self.tree.get_children(iid):
                self.tree.item(iid, open=True)
                self._expandir(iid)
