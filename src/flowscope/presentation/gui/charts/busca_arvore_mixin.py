"""Orquestração da busca nas árvores de Notícias e Documentos.

O mixin monta o cluster de busca, valida a consulta, submete a leitura/casamento
em background, aplica o filtro por ``detach``/``move`` preservando a estrutura
original e restaura a árvore ao limpar. Os painéis fornecem a view da árvore e
os callbacks de estado vazio/pré-visualização já existentes.
"""

import logging
import tkinter as tk
from collections.abc import Callable

from flowscope.application.documentos.busca import (
    BuscaInvalida,
    TempoBuscaExcedido,
    validar_consulta,
)
from flowscope.presentation.gui.background.job import Politica
from flowscope.presentation.gui.background.manager import BackgroundManager
from flowscope.presentation.gui.charts.busca_arvore import (
    CasamentoBusca,
    NoBusca,
    calcular_visiveis,
    capturar_nos_busca,
    executar_busca_arvore,
)

logger = logging.getLogger("flowscope")

__all__ = ["GRUPO_BUSCA", "BuscaArvoreMixin"]

GRUPO_BUSCA = "busca-arvore"
_MENSAGEM_SEM_RESULTADO = "Nenhum resultado para a busca"
_MENSAGEM_FALHA = "Não foi possível concluir a busca."


class BuscaArvoreMixin:
    """Filtra a árvore do painel por consulta textual ou expressão regular."""

    def _montar_busca_toolbar(
        self: "BuscaArvoreMixin",
        barra: tk.Widget,
        *,
        icon_loader: Callable[[str], object] | None = None,
    ) -> object:
        """Adiciona o cluster de busca alinhado à direita da barra."""
        from flowscope.presentation.gui.widgets.busca_toolbar import BuscaToolbar

        self._busca_icon_loader = icon_loader
        toolbar = BuscaToolbar(
            barra,
            icon_loader=icon_loader,
            on_buscar=self._on_buscar_busca_arvore,
            on_limpar=self.limpar_filtro_busca,
        )
        toolbar.frame.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=2)
        self._busca_toolbar = toolbar
        return toolbar

    def _on_buscar_busca_arvore(self: "BuscaArvoreMixin", texto: str, regex: bool) -> None:
        """Valida a consulta e submete a busca ao gerenciador de background."""
        try:
            consulta = validar_consulta(texto, regex)
        except BuscaInvalida as exc:
            self._busca_informar(str(exc))
            return
        self._busca_geracao = getattr(self, "_busca_geracao", 0) + 1
        geracao = self._busca_geracao
        self._busca_cancelar_ativa()
        nos = self._busca_garantir_snapshot()
        store = getattr(self, "_text_store", None)

        def _trabalho(ctx: object) -> None:
            casamento = executar_busca_arvore(consulta, nos, store, ctx=ctx)
            ctx.resultado(casamento)  # type: ignore[attr-defined]

        self._busca_handle = self._busca_background().submit(
            _trabalho,
            grupo=GRUPO_BUSCA,
            politica=Politica.LATEST_WINS,
            chave=geracao,
            ao_resultado=lambda evento, g=geracao: self._busca_ao_resultado(
                g, evento
            ),
            ao_erro=lambda evento, g=geracao: self._busca_ao_erro(g, evento),
        )

    def _busca_garantir_snapshot(self: "BuscaArvoreMixin") -> tuple[NoBusca, ...]:
        """Captura o snapshot completo da árvore uma única vez por filtragem."""
        nos = getattr(self, "_busca_nos", None)
        if nos is not None:
            return nos
        nos = capturar_nos_busca(
            self._view,  # type: ignore[attr-defined]
            chave_arquivo=self._busca_chave_arquivo(),
        )
        self._busca_nos = nos
        self._busca_tinha_conteudo = bool(nos)
        self._busca_rotulo_vazio_anterior = self._busca_texto_vazio()
        return nos

    def _busca_chave_arquivo(self: "BuscaArvoreMixin") -> object:
        summary = getattr(self, "_summary", None)
        chave = getattr(summary, "chave", None)
        return chave if callable(chave) else None

    def _busca_texto_vazio(self: "BuscaArvoreMixin") -> str | None:
        label = getattr(self, "_empty_label", None)
        if label is None:
            return None
        try:
            return str(label.cget("text"))
        except Exception:
            return None

    def _busca_ao_resultado(self: "BuscaArvoreMixin", geracao: int, evento: object) -> None:
        if geracao != getattr(self, "_busca_geracao", None):
            return
        casamento = getattr(evento, "valor", None)
        if isinstance(casamento, CasamentoBusca):
            self._busca_aplicar_casamento(casamento)

    def _busca_ao_erro(self: "BuscaArvoreMixin", geracao: int, evento: object) -> None:
        if geracao != getattr(self, "_busca_geracao", None):
            return
        exc = getattr(evento, "excecao", None)
        if isinstance(exc, TempoBuscaExcedido):
            self._busca_informar(str(exc))
            return
        logger.warning("Falha na busca da árvore", exc_info=exc)
        self._busca_informar(_MENSAGEM_FALHA)

    def _busca_aplicar_casamento(self: "BuscaArvoreMixin", casamento: CasamentoBusca) -> None:
        """Aplica o resultado da busca à árvore na thread do Tk."""
        nos = getattr(self, "_busca_nos", None)
        if nos is None:
            nos = self._busca_garantir_snapshot()
        visiveis = calcular_visiveis(nos, casamento)
        self._busca_visiveis = visiveis
        self._busca_ativa = True
        self._busca_reinserir(nos)
        self._busca_ocultar(nos, visiveis)
        if visiveis:
            if getattr(self, "_busca_tinha_conteudo", False):
                self._show_content()  # type: ignore[attr-defined]
            self._busca_abrir_ancestrais(nos, visiveis)
        else:
            self._busca_exibir_sem_resultado()
        self._busca_atualizar_selecao(visiveis)

    def _busca_reinserir(self: "BuscaArvoreMixin", nos: tuple[NoBusca, ...]) -> None:
        tree = self._view.tree  # type: ignore[attr-defined]
        for no in nos:
            tree.move(no.iid, no.pai, no.ordem)

    def _busca_ocultar(
        self: "BuscaArvoreMixin", nos: tuple[NoBusca, ...], visiveis: frozenset[str]
    ) -> None:
        tree = self._view.tree  # type: ignore[attr-defined]
        pais_visiveis = set(visiveis) | {""}
        for no in nos:
            if no.iid not in visiveis and no.pai in pais_visiveis:
                tree.detach(no.iid)

    def _busca_abrir_ancestrais(
        self: "BuscaArvoreMixin", nos: tuple[NoBusca, ...], visiveis: frozenset[str]
    ) -> None:
        tree = self._view.tree  # type: ignore[attr-defined]
        pais = {no.pai for no in nos if no.iid in visiveis}
        for iid in visiveis & pais:
            tree.item(iid, open=True)

    def _busca_atualizar_selecao(self: "BuscaArvoreMixin", visiveis: frozenset[str]) -> None:
        tree = self._view.tree  # type: ignore[attr-defined]
        selecao = tuple(tree.selection())
        ocultos = [iid for iid in selecao if iid not in visiveis]
        if not ocultos:
            return
        tree.selection_remove(*ocultos)
        self._busca_limpar_preview()

    def _busca_limpar_preview(self: "BuscaArvoreMixin") -> None:
        set_text = getattr(self, "_set_preview_text", None)
        if callable(set_text):
            set_text("")
        atualizar = getattr(self, "_atualizar_botao_abrir", None)
        if callable(atualizar):
            atualizar()

    def _busca_exibir_sem_resultado(self: "BuscaArvoreMixin") -> None:
        show_empty = getattr(self, "_show_empty", None)
        if callable(show_empty):
            show_empty(_MENSAGEM_SEM_RESULTADO)

    def limpar_filtro_busca(self: "BuscaArvoreMixin") -> None:
        """Restaura a árvore completa, estrutura e expansão originais."""
        self._busca_geracao = getattr(self, "_busca_geracao", 0) + 1
        self._busca_cancelar_ativa()
        nos = getattr(self, "_busca_nos", None)
        if nos is not None:
            self._busca_restaurar_arvore(nos)
        self._busca_nos = None
        self._busca_visiveis = None
        self._busca_ativa = False

    def _busca_restaurar_arvore(self: "BuscaArvoreMixin", nos: tuple[NoBusca, ...]) -> None:
        self._busca_reinserir(nos)
        tree = self._view.tree  # type: ignore[attr-defined]
        for no in nos:
            tree.item(no.iid, open=no.aberto)
        if getattr(self, "_busca_tinha_conteudo", False):
            self._show_content()  # type: ignore[attr-defined]
            self._busca_restaurar_rotulo_vazio()
        else:
            mensagem = (
                getattr(self, "_busca_rotulo_vazio_anterior", None)
                or _MENSAGEM_SEM_RESULTADO
            )
            self._show_empty(mensagem)  # type: ignore[attr-defined]

    def _busca_restaurar_rotulo_vazio(self: "BuscaArvoreMixin") -> None:
        label = getattr(self, "_empty_label", None)
        anterior = getattr(self, "_busca_rotulo_vazio_anterior", None)
        if label is not None and anterior is not None:
            try:
                label.config(text=anterior)
            except Exception:
                pass

    def reiniciar_busca_arvore(self: "BuscaArvoreMixin") -> None:
        """Descarta filtro, snapshot e busca ativa ao remontar a árvore."""
        self._busca_geracao = getattr(self, "_busca_geracao", 0) + 1
        self._busca_cancelar_ativa()
        self._busca_nos = None
        self._busca_visiveis = None
        self._busca_ativa = False
        self._busca_tinha_conteudo = False
        self._busca_rotulo_vazio_anterior = None
        toolbar = getattr(self, "_busca_toolbar", None)
        if toolbar is not None:
            limpar = getattr(toolbar, "limpar_campo", None)
            if callable(limpar):
                limpar()

    def _busca_cancelar_ativa(self: "BuscaArvoreMixin") -> None:
        manager = getattr(self, "_busca_manager", None)
        self._busca_handle = None
        if manager is None:
            return
        cancelar = getattr(manager, "cancel_group", None)
        if callable(cancelar):
            try:
                cancelar(GRUPO_BUSCA)
            except Exception:
                logger.warning("Falha ao cancelar busca", exc_info=True)

    def _busca_background(self: "BuscaArvoreMixin") -> BackgroundManager:
        manager = getattr(self, "_busca_manager", None)
        if manager is None:
            manager = BackgroundManager(self.frame.after)  # type: ignore[attr-defined]
            self._busca_manager = manager
        return manager

    def _busca_informar(self: "BuscaArvoreMixin", mensagem: str, icone: str = "⚠") -> None:
        status = getattr(self, "_status", None)
        if callable(status):
            status(mensagem, icone)
            return
        callback = getattr(self, "_status_callback", None)
        if callable(callback):
            callback(mensagem, icone)
