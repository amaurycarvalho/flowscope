"""Cluster reutilizável de busca para as barras de Notícias e Documentos.

Expõe campo de texto, checkbox `Regex` desmarcado por padrão e botão de busca
com ícone `edit-find.png`, sem botão de limpeza. A busca só é disparada pelo
botão; digitar ou marcar o checkbox não filtra a árvore, mas apagar todo o
conteúdo do campo aciona a limpeza do filtro.
"""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from flowscope.presentation.gui.widgets.tooltip import ToolTip

__all__ = [
    "BuscaToolbar",
    "busca_habilitada",
    "deve_limpar_filtro",
    "modo_botao",
]

_DICA_BUSCAR = "Buscar na árvore"
_DICA_CAMPO = "Digite o texto para buscar na árvore"
_DICA_REGEX = "Interpretar o texto como expressão regular"


def busca_habilitada(texto: str) -> bool:
    """Indica se o botão de busca deve estar habilitado para o campo."""
    return bool(texto)


def deve_limpar_filtro(texto: str, vazio_anterior: bool) -> bool:
    """Indica se a mudança do campo acabou de esvaziá-lo por completo."""
    return not texto and not vazio_anterior


def modo_botao(icon_loader: Callable[[str], object] | None) -> str:
    """Decide entre botão com ícone ou fallback textual."""
    return "icone" if callable(icon_loader) else "texto"


class BuscaToolbar:
    """Controles de busca alinhados à direita dentro de uma barra."""

    def __init__(
        self: "BuscaToolbar",
        parent: tk.Widget,
        *,
        icon_loader: Callable[[str], object] | None = None,
        on_buscar: Callable[[str, bool], None],
        on_limpar: Callable[[], None],
    ) -> None:
        """Constrói campo, checkbox e botão de busca, sem botão de limpeza."""
        self._icon_loader = icon_loader
        self._on_buscar_cb = on_buscar
        self._on_limpar_cb = on_limpar
        self._icon_refs: list[object] = []
        self._vazio_anterior = True
        self._suprimir_limpeza = False
        self.frame = tk.Frame(parent)
        self.texto = tk.StringVar(master=self.frame, value="")
        self.regex = tk.BooleanVar(master=self.frame, value=False)
        self.entry = ttk.Entry(
            self.frame, textvariable=self.texto, width=16
        )
        self.regex_check = ttk.Checkbutton(
            self.frame, text="Regex", variable=self.regex
        )
        self.search_btn = self._criar_botao(
            "edit-find.png", "Buscar", self._on_buscar, _DICA_BUSCAR
        )
        self.search_btn.pack(side=tk.RIGHT, padx=2)
        self.regex_check.pack(side=tk.RIGHT, padx=2)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        ToolTip(self.entry, _DICA_CAMPO)
        ToolTip(self.regex_check, _DICA_REGEX)
        self.texto.trace_add("write", self._ao_mudar_texto)
        self._atualizar_estado()

    def _criar_botao(
        self: "BuscaToolbar",
        icone: str,
        texto: str,
        comando: Callable[[], None],
        dica: str,
    ) -> ttk.Button:
        imagem = self._carregar_icone(icone)
        if imagem is not None:
            botao = ttk.Button(self.frame, image=imagem, command=comando)
        else:
            botao = ttk.Button(self.frame, text=texto, command=comando)
        ToolTip(botao, dica)
        return botao

    def _carregar_icone(self: "BuscaToolbar", nome: str) -> object | None:
        if modo_botao(self._icon_loader) != "icone":
            return None
        try:
            imagem = self._icon_loader(nome)  # type: ignore[misc]
        except Exception:
            return None
        if imagem is None:
            return None
        self._icon_refs.append(imagem)
        return imagem

    def _atualizar_estado(self: "BuscaToolbar") -> None:
        self.search_btn.config(
            state=tk.NORMAL if busca_habilitada(self.texto.get()) else tk.DISABLED
        )

    def _ao_mudar_texto(self: "BuscaToolbar", *_args: object) -> None:
        texto = self.texto.get()
        self._atualizar_estado()
        limpar = (
            deve_limpar_filtro(texto, self._vazio_anterior)
            and not self._suprimir_limpeza
        )
        self._vazio_anterior = not texto
        if limpar:
            self._on_limpar_cb()

    def _on_buscar(self: "BuscaToolbar") -> None:
        texto = self.texto.get()
        if not busca_habilitada(texto):
            return
        self._on_buscar_cb(texto, bool(self.regex.get()))

    def limpar_campo(self: "BuscaToolbar") -> None:
        """Esvazia o campo sem acionar a restauração do filtro."""
        self._suprimir_limpeza = True
        try:
            self.texto.set("")
        finally:
            self._suprimir_limpeza = False
        self._vazio_anterior = True

    def all_buttons(self: "BuscaToolbar") -> list[tk.Widget]:
        """Retorna o botão do cluster para integração com bloqueios."""
        return [self.search_btn]
