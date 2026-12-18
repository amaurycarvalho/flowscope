"""Testes headless do mixin de busca na árvore."""

from types import SimpleNamespace

from flowscope.application.documentos.busca import TempoBuscaExcedido
from flowscope.domain.documents import DocumentoArquivo
from flowscope.presentation.gui.charts.busca_arvore import CasamentoBusca
from flowscope.presentation.gui.charts.busca_arvore_mixin import (
    GRUPO_BUSCA,
    BuscaArvoreMixin,
)
from flowscope.presentation.gui.charts.noticias_panel import NoticiasPanel
from flowscope.presentation.gui.charts.document_tree_panel import DocumentTreePanel
from flowscope.presentation.gui.widgets.busca_toolbar import busca_habilitada


class FakeTree:
    """Treeview falsa com estrutura, detach, move, open e seleção."""

    def __init__(self, especificacao: dict[str, dict]) -> None:
        self._dados = especificacao
        self._children: dict[str, list[str]] = {
            iid: list(dados.get("children", ()))
            for iid, dados in especificacao.items()
        }
        self._children.setdefault("", list(especificacao[""].get("children", ())))
        self.selecao: list[str] = []
        self.movimentos: list[tuple[str, str, int]] = []
        self.destacados: list[str] = []

    def get_children(self, iid: str) -> tuple[str, ...]:
        return tuple(self._children.get(iid, ()))

    def item(self, iid: str, option: str | None = None, **kwargs: object) -> object:
        if option == "text":
            return self._dados[iid]["text"]
        if option == "open":
            return self._dados[iid].get("open", False)
        if "open" in kwargs:
            self._dados[iid]["open"] = bool(kwargs["open"])
        return None

    def move(self, iid: str, parent: str, index: int) -> None:
        self._remover_dos_pais(iid)
        self._children.setdefault(parent, []).insert(index, iid)
        self.movimentos.append((iid, parent, index))

    def detach(self, iid: str) -> None:
        self._remover_dos_pais(iid)
        self.destacados.append(iid)

    def _remover_dos_pais(self, iid: str) -> None:
        for filhos in self._children.values():
            if iid in filhos:
                filhos.remove(iid)

    def limpar(self) -> None:
        self._children = {iid: [] for iid in self._children}
        self.selecao = []

    def selection(self) -> tuple[str, ...]:
        return tuple(self.selecao)

    def selection_remove(self, *iids: str) -> None:
        self.selecao = [iid for iid in self.selecao if iid not in iids]


def _arquivo(nome: str, **kwargs) -> DocumentoArquivo:
    return DocumentoArquivo(
        ticker="PETR4",
        ano=2024,
        mes=1,
        categoria="Fato Relevante",
        nome=nome,
        tipo="pdf",
        caminho=f"/tmp/{nome}",
        **kwargs,
    )


def _view() -> object:
    tree = FakeTree(
        {
            "": {"children": ("r",)},
            "r": {"text": "Raiz", "open": True, "children": ("g1", "g2")},
            "g1": {"text": "2024", "open": True, "children": ("a", "b")},
            "g2": {"text": "2025", "open": False, "children": ("c",)},
            "a": {"text": "A.pdf", "open": False, "children": ()},
            "b": {"text": "B.pdf", "open": False, "children": ()},
            "c": {"text": "C.pdf", "open": False, "children": ()},
        }
    )
    return SimpleNamespace(
        tree=tree,
        itens={
            "a": _arquivo("A.pdf", short_summary="resumo alfa"),
            "b": _arquivo("B.pdf", long_summary="resumo beta"),
            "c": _arquivo("C.pdf"),
        },
        grupos={
            "r": SimpleNamespace(texto=None),
            "g1": SimpleNamespace(texto=None),
            "g2": SimpleNamespace(texto=None),
        },
        guidances={},
        por_caminho={},
    )


class FakeManager:
    """Gerenciador falso que captura submissões e cancelamentos."""

    def __init__(self) -> None:
        self.submissoes: list[dict] = []
        self.cancelados: list[str] = []

    def submit(self, trabalho, **kwargs):
        self.submissoes.append({"trabalho": trabalho, **kwargs})
        return SimpleNamespace(id=len(self.submissoes))

    def cancel_group(self, grupo: str) -> None:
        self.cancelados.append(grupo)


class FakeCtx:
    """Contexto de job síncrono para os testes."""

    def __init__(self) -> None:
        self.valor = None

    def raise_if_cancelled(self) -> None:
        return None

    def resultado(self, valor: object = None, **kwargs: object) -> None:
        self.valor = valor


class FakeLabel:
    """Label mínima para o estado vazio."""

    def __init__(self, texto: str) -> None:
        self.texto = texto

    def cget(self, _opcao: str) -> str:
        return self.texto

    def config(self, **kwargs: object) -> None:
        self.texto = str(kwargs.get("text", self.texto))


class PainelFake(BuscaArvoreMixin):
    """Painel mínimo que exercita o mixin sem Tk."""

    def __init__(self, store: object | None = None) -> None:
        self._view = _view()
        self._text_store = store or SimpleNamespace(textos=lambda _e: {})
        self._summary = SimpleNamespace(chave=lambda a: f"chave/{a.nome}")
        self._empty_label = FakeLabel("Sem itens")
        self._conteudo_visivel = True
        self._preview = "inicial"
        self._status: list[tuple[str, str]] = []
        self._status_callback = lambda msg, icon: self._status.append((msg, icon))
        self._busca_manager = FakeManager()
        self.toolbar = SimpleNamespace(limpar_campo=lambda: setattr(self, "campo", ""))

    def _show_empty(self, msg: str) -> None:
        self._conteudo_visivel = False
        self._empty_label.config(text=msg)

    def _show_content(self) -> None:
        self._conteudo_visivel = True

    def _set_preview_text(self, texto: str) -> None:
        self._preview = texto

    def _atualizar_botao_abrir(self) -> None:
        return None

    def buscar(self, texto: str, regex: bool = False) -> None:
        self._on_buscar_busca_arvore(texto, regex)

    def executar_ultima(self) -> None:
        submissao = self._busca_manager.submissoes[-1]
        ctx = FakeCtx()
        submissao["trabalho"](ctx)
        submissao["ao_resultado"](SimpleNamespace(valor=ctx.valor))


class TestAplicacaoFiltro:
    """Filtragem por rótulo, resumo/texto, ancestrais e estado vazio."""

    def test_filtra_por_rotulo_e_mostra_ancestrais(self) -> None:
        painel = PainelFake()
        painel.buscar("A.pdf")
        painel.executar_ultima()
        tree = painel._view.tree
        assert tree.get_children("r") == ("g1",)
        assert tree.get_children("g1") == ("a",)
        assert "g2" in tree.destacados
        assert tree.item("r", "open") is True
        assert tree.item("g1", "open") is True

    def test_filtra_por_resumo_e_texto_em_cache(self) -> None:
        store = SimpleNamespace(textos=lambda escopo: {"chave/C.pdf": "texto gama"})
        painel = PainelFake(store=store)
        painel.buscar("gama")
        painel.executar_ultima()
        assert painel._view.tree.get_children("g2") == ("c",)
        painel.buscar("beta")
        painel.executar_ultima()
        assert painel._view.tree.get_children("g1") == ("b",)

    def test_sem_resultado_exibe_estado_vazio(self) -> None:
        painel = PainelFake()
        painel.buscar("inexistente")
        painel.executar_ultima()
        assert painel._conteudo_visivel is False
        assert painel._empty_label.texto == "Nenhum resultado para a busca"
        assert painel._view.tree.get_children("") == ()

    def test_selecao_visivel_preservada_e_oculta_limpa(self) -> None:
        painel = PainelFake()
        tree = painel._view.tree
        tree.selecao = ["a"]
        painel.buscar("A.pdf")
        painel.executar_ultima()
        assert tree.selection() == ("a",)
        assert painel._preview == "inicial"
        painel.buscar("C.pdf")
        painel.executar_ultima()
        assert tree.selection() == ()
        assert painel._preview == ""

    def test_limpeza_restaura_ordem_expansao_e_estado(self) -> None:
        painel = PainelFake()
        tree = painel._view.tree
        painel.buscar("C.pdf")
        painel.executar_ultima()
        painel.limpar_filtro_busca()
        assert tree.get_children("") == ("r",)
        assert tree.get_children("r") == ("g1", "g2")
        assert tree.get_children("g1") == ("a", "b")
        assert tree.item("r", "open") is True
        assert tree.item("g1", "open") is True
        assert tree.item("g2", "open") is False
        assert painel._conteudo_visivel is True
        assert painel._empty_label.texto == "Sem itens"


class TestOrquestracaoBusca:
    """Validação, geração, cancelamento e descarte de resultados obsoletos."""

    def test_validacao_invalida_nao_altera_arvore(self) -> None:
        painel = PainelFake()
        antes = painel._view.tree.get_children("r")
        painel.buscar("ab")
        assert painel._busca_manager.submissoes == []
        assert painel._view.tree.get_children("r") == antes
        assert "3 caracteres" in painel._status[-1][0]

    def test_regex_invalida_informa_status(self) -> None:
        painel = PainelFake()
        painel.buscar("(", regex=True)
        assert painel._busca_manager.submissoes == []
        assert "inválida" in painel._status[-1][0]

    def test_resultado_obsoleto_e_descartado(self) -> None:
        painel = PainelFake()
        painel.buscar("A.pdf")
        antigo = painel._busca_manager.submissoes[-1]
        painel.buscar("C.pdf")
        assert GRUPO_BUSCA in painel._busca_manager.cancelados
        antigo["ao_resultado"](
            SimpleNamespace(
                valor=CasamentoBusca(correspondentes=frozenset({"a"}))
            )
        )
        assert painel._view.tree.get_children("g2") == ("c",)
        assert painel._view.tree.get_children("g1") == ("a", "b")

    def test_erro_timeout_informa_sem_alterar_arvore(self) -> None:
        painel = PainelFake()
        painel.buscar("A.pdf")
        geracao = painel._busca_geracao
        antes = painel._view.tree.get_children("r")
        painel._busca_ao_erro(
            geracao, SimpleNamespace(excecao=TempoBuscaExcedido("tempo limite"))
        )
        assert painel._view.tree.get_children("r") == antes
        assert "tempo limite" in painel._status[-1][0]

    def test_reiniciar_descarta_filtro_e_cancela_busca(self) -> None:
        painel = PainelFake()
        painel._busca_toolbar = painel.toolbar
        painel.campo = "A.pdf"
        painel.buscar("A.pdf")
        painel.executar_ultima()
        painel.reiniciar_busca_arvore()
        assert painel._busca_nos is None
        assert painel._busca_ativa is False
        assert painel.campo == ""
        assert GRUPO_BUSCA in painel._busca_manager.cancelados

    def test_habilitacao_busca_usa_campo_nao_vazio(self) -> None:
        assert busca_habilitada("A") is True


class _ViewNoticias:
    """View mínima da sub-aba Notícias para testes headless do painel."""

    def __init__(self) -> None:
        self.tree = FakeTree(
            {
                "": {"children": ("n",)},
                "n": {"text": "Notícias", "open": True, "children": ("s",)},
                "s": {"text": "Censuras Públicas", "open": False, "children": ("g",)},
                "g": {"text": "2024", "open": False, "children": ("a", "b")},
                "a": {"text": "A.pdf", "open": False, "children": ()},
                "b": {"text": "B.pdf", "open": False, "children": ()},
            }
        )
        self.itens = {
            "a": DocumentoArquivo(
                ticker="NOTICIAS",
                ano=2024,
                mes=1,
                categoria="Censuras Públicas",
                nome="A.pdf",
                tipo="html",
                caminho="/tmp/A.pdf",
                short_summary="resumo notícia alfa",
            ),
            "b": DocumentoArquivo(
                ticker="NOTICIAS",
                ano=2024,
                mes=1,
                categoria="Censuras Públicas",
                nome="B.pdf",
                tipo="html",
                caminho="/tmp/B.pdf",
                long_summary="resumo notícia beta",
            ),
        }
        self.grupos = {
            "n": SimpleNamespace(texto=None),
            "s": SimpleNamespace(texto=None),
            "g": SimpleNamespace(texto=None),
        }
        self.guidances = {}
        self.por_caminho = {}

    def limpar(self) -> None:
        self.tree.limpar()
        self.itens.clear()
        self.grupos.clear()
        self.guidances.clear()
        self.por_caminho.clear()


class _PainelNoticiasHeadless(NoticiasPanel):
    """Painel de Notícias sem Tk que exercita a integração da busca."""

    def __init__(self, store: object | None = None) -> None:
        self._view = _ViewNoticias()
        self._itens = self._view.itens
        self._grupos = self._view.grupos
        self._por_caminho = self._view.por_caminho
        self._text_store = store or SimpleNamespace(textos=lambda _e: {})
        self._summary = SimpleNamespace(chave=lambda a: f"chave/{a.nome}")
        self._empty_label = FakeLabel("Sem notícias em cache")
        self._conteudo_visivel = True
        self._preview = ""
        self._preview_cache: dict = {}
        self._catalogo_noticias = None
        self._req_id = 0
        self._status: list[tuple[str, str]] = []
        self._status_callback = lambda msg, icon: self._status.append((msg, icon))
        self._busca_manager = FakeManager()
        self._busca_toolbar = SimpleNamespace(
            limpar_campo=lambda: setattr(self, "campo", "")
        )
        self.campo = ""

    def _show_empty(self, msg: str) -> None:
        self._conteudo_visivel = False
        self._empty_label.config(text=msg)

    def _show_content(self) -> None:
        self._conteudo_visivel = True

    def _set_preview_text(self, texto: str) -> None:
        self._preview = texto

    def _atualizar_botao_abrir(self) -> None:
        return None

    def _status(self, msg: str, icon: str = "") -> None:
        self._status.append((msg, icon))

    def buscar(self, texto: str, regex: bool = False) -> None:
        self._on_buscar_busca_arvore(texto, regex)

    def executar(self) -> None:
        submissao = self._busca_manager.submissoes[-1]
        ctx = FakeCtx()
        submissao["trabalho"](ctx)
        submissao["ao_resultado"](SimpleNamespace(valor=ctx.valor))


class TestIntegracaoNoticias:
    """Busca na árvore de notícias, seleção, limpeza e remontagem."""

    def test_casa_resumo_e_texto_em_cache(self) -> None:
        store = SimpleNamespace(
            textos=lambda escopo: {"chave/B.pdf": "conteúdo extraído gama"}
        )
        painel = _PainelNoticiasHeadless(store=store)
        painel.buscar("gama")
        painel.executar()
        assert painel._view.tree.get_children("g") == ("b",)
        assert painel._view.tree.get_children("s") == ("g",)

    def test_sem_resultado_e_limpeza_restauram_arvore(self) -> None:
        painel = _PainelNoticiasHeadless()
        painel.buscar("inexistente")
        painel.executar()
        assert painel._conteudo_visivel is False
        assert painel._empty_label.texto == "Nenhum resultado para a busca"
        painel.limpar_filtro_busca()
        assert painel._view.tree.get_children("n") == ("s",)
        assert painel._view.tree.get_children("g") == ("a", "b")
        assert painel._conteudo_visivel is True
        assert painel._empty_label.texto == "Sem notícias em cache"

    def test_selecao_preservada_quando_visivel(self) -> None:
        painel = _PainelNoticiasHeadless()
        painel._view.tree.selecao = ["a"]
        painel._preview = "texto do artigo"
        painel.buscar("alfa")
        painel.executar()
        assert painel._view.tree.selection() == ("a",)
        assert painel._preview == "texto do artigo"

    def test_remontagem_descarta_busca_em_andamento(self) -> None:
        painel = _PainelNoticiasHeadless()
        painel.buscar("A.pdf")
        antiga = painel._busca_manager.submissoes[-1]
        painel.campo = "A.pdf"
        painel._limpar()
        assert painel._busca_nos is None
        assert painel.campo == ""
        assert GRUPO_BUSCA in painel._busca_manager.cancelados
        antiga["ao_resultado"](
            SimpleNamespace(
                valor=CasamentoBusca(correspondentes=frozenset({"a"}))
            )
        )
        assert painel._view.tree.get_children("") == ()
        assert painel._conteudo_visivel is True


class _ViewDocumentos:
    """View mínima da sub-aba Documentos com ramos extras."""

    def __init__(self) -> None:
        self.tree = FakeTree(
            {
                "": {"children": ("t",)},
                "t": {
                    "text": "ALZR11",
                    "open": True,
                    "children": ("docs", "guid", "dir"),
                },
                "docs": {"text": "Documentos", "open": False, "children": ("ano",)},
                "ano": {"text": "2024", "open": False, "children": ("mes",)},
                "mes": {"text": "01", "open": False, "children": ("cat",)},
                "cat": {
                    "text": "Fato Relevante",
                    "open": False,
                    "children": ("d",),
                },
                "d": {"text": "doc.pdf", "open": False, "children": ()},
                "guid": {"text": "Guidance", "open": False, "children": ("gy",)},
                "gy": {"text": "2024", "open": False, "children": ("gm",)},
                "gm": {"text": "01", "open": False, "children": ("gf",)},
                "gf": {
                    "text": "Orientação exclusiva",
                    "open": False,
                    "children": (),
                },
                "dir": {
                    "text": "Direitos e obrigações",
                    "open": False,
                    "children": ("tit",),
                },
                "tit": {"text": "Título legal", "open": False, "children": ()},
            }
        )
        self.itens = {
            "d": DocumentoArquivo(
                ticker="ALZR11",
                ano=2024,
                mes=1,
                categoria="Fato Relevante",
                nome="doc.pdf",
                tipo="pdf",
                caminho="/tmp/doc.pdf",
                short_summary="resumo documento alfa",
            )
        }
        self.grupos = {
            "t": SimpleNamespace(texto=None),
            "docs": SimpleNamespace(texto=None),
            "ano": SimpleNamespace(texto=None),
            "mes": SimpleNamespace(texto=None),
            "cat": SimpleNamespace(texto=None),
            "guid": SimpleNamespace(texto=None),
            "gy": SimpleNamespace(texto=None),
            "gm": SimpleNamespace(texto=None),
            "dir": SimpleNamespace(texto="Texto de direitos"),
            "tit": SimpleNamespace(texto="Texto do título"),
        }
        self.guidances = {"gf": SimpleNamespace(texto="Orientação exclusiva")}
        self.por_caminho = {}

    def limpar(self) -> None:
        self.tree.limpar()
        self.itens.clear()
        self.grupos.clear()
        self.guidances.clear()
        self.por_caminho.clear()


class _PainelDocumentosHeadless(DocumentTreePanel):
    """Painel de Documentos sem Tk que exercita a integração da busca."""

    def __init__(self, store: object | None = None) -> None:
        self._view = _ViewDocumentos()
        self._itens = self._view.itens
        self._grupos = self._view.grupos
        self._guidances_folhas = self._view.guidances
        self._por_caminho = self._view.por_caminho
        self._guidances: list = []
        self._guidance_pendentes: frozenset = frozenset()
        self._titulos_itens: dict = {}
        self._titulos_arvore = None
        self._catalogo_atual = None
        self._current_ticker = "ALZR11"
        self._text_store = store or SimpleNamespace(textos=lambda _e: {})
        self._summary = SimpleNamespace(chave=lambda a: f"chave/{a.nome}")
        self._empty_label = FakeLabel("Sem dados")
        self._conteudo_visivel = True
        self._preview = ""
        self._preview_cache: dict = {}
        self._req_id = 0
        self._status: list[tuple[str, str]] = []
        self._status_callback = lambda msg, icon: self._status.append((msg, icon))
        self._busca_manager = FakeManager()
        self._busca_toolbar = SimpleNamespace(
            limpar_campo=lambda: setattr(self, "campo", "")
        )
        self.campo = ""

    def _show_empty(self, msg: str) -> None:
        self._conteudo_visivel = False
        self._empty_label.config(text=msg)

    def _show_content(self) -> None:
        self._conteudo_visivel = True

    def _set_preview_text(self, texto: str) -> None:
        self._preview = texto

    def _atualizar_botao_abrir(self) -> None:
        return None

    def buscar(self, texto: str, regex: bool = False) -> None:
        self._on_buscar_busca_arvore(texto, regex)

    def executar(self) -> None:
        submissao = self._busca_manager.submissoes[-1]
        ctx = FakeCtx()
        submissao["trabalho"](ctx)
        submissao["ao_resultado"](SimpleNamespace(valor=ctx.valor))


class TestIntegracaoDocumentos:
    """Busca na árvore de documentos com ramos extras e troca de ticker."""

    def test_casa_resumo_e_texto_em_cache(self) -> None:
        store = SimpleNamespace(
            textos=lambda escopo: {"chave/doc.pdf": "conteúdo extraído gama"}
        )
        painel = _PainelDocumentosHeadless(store=store)
        painel.buscar("gama")
        painel.executar()
        assert painel._view.tree.get_children("cat") == ("d",)
        assert painel._view.tree.get_children("docs") == ("ano",)
        painel.buscar("alfa")
        painel.executar()
        assert painel._view.tree.get_children("cat") == ("d",)

    def test_casa_guidance_texto_de_grupo_e_titulo(self) -> None:
        painel = _PainelDocumentosHeadless()
        painel.buscar("exclusiva")
        painel.executar()
        assert painel._view.tree.get_children("gm") == ("gf",)
        painel.buscar("texto de direitos")
        painel.executar()
        assert "dir" in painel._view.tree.get_children("t")
        assert painel._view.tree.get_children("dir") == ()
        painel.buscar("texto do título")
        painel.executar()
        assert painel._view.tree.get_children("dir") == ("tit",)

    def test_sem_resultado_e_limpeza_restauram_arvore(self) -> None:
        painel = _PainelDocumentosHeadless()
        painel.buscar("inexistente")
        painel.executar()
        assert painel._conteudo_visivel is False
        assert painel._empty_label.texto == "Nenhum resultado para a busca"
        painel.limpar_filtro_busca()
        assert painel._view.tree.get_children("t") == ("docs", "guid", "dir")
        assert painel._conteudo_visivel is True
        assert painel._empty_label.texto == "Sem dados"

    def test_selecao_preview_preservados_ou_limpos(self) -> None:
        painel = _PainelDocumentosHeadless()
        painel._view.tree.selecao = ["d"]
        painel._preview = "texto do documento"
        painel.buscar("alfa")
        painel.executar()
        assert painel._view.tree.selection() == ("d",)
        assert painel._preview == "texto do documento"
        painel.buscar("exclusiva")
        painel.executar()
        assert painel._view.tree.selection() == ()
        assert painel._preview == ""

    def test_remontagem_ou_troca_ticker_descarta_busca(self) -> None:
        painel = _PainelDocumentosHeadless()
        painel.buscar("alpha")
        antiga = painel._busca_manager.submissoes[-1]
        painel.campo = "alpha"
        painel._limpar_nos()
        assert painel._busca_nos is None
        assert painel.campo == ""
        assert GRUPO_BUSCA in painel._busca_manager.cancelados
        antiga["ao_resultado"](
            SimpleNamespace(
                valor=CasamentoBusca(correspondentes=frozenset({"d"}))
            )
        )
        assert painel._view.tree.get_children("") == ()
