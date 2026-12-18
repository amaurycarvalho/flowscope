"""Testes headless da sub-aba Mapa Mental, árvore e estados."""

from pathlib import Path
from unittest.mock import MagicMock

from flowscope.domain.mapa_mental import (
    Classificacao,
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    derivar_arvore,
)
from flowscope.presentation.gui.charts.mapa_mental_panel import (
    TEXTO_SEM_MAPA,
    MapaMentalPanel,
    MapaMentalTreeView,
)


class _Store:
    def __init__(self, mapas: dict[str, MapaMental] | None = None) -> None:
        self.mapas = mapas or {}

    def obter(self, ticker: str) -> MapaMental | None:
        return self.mapas.get(ticker)

    def salvar(self, mapa: MapaMental) -> None:
        self.mapas[mapa.ticker] = mapa

    def tickers(self) -> list[str]:
        return sorted(self.mapas)

    def paths(self) -> list[Path]:
        return []

    def caminho(self, ticker: str) -> Path:
        return Path(f"{ticker}.json")


class _Botao:
    def __init__(self) -> None:
        self.state = "disabled"

    def config(self, **kwargs: object) -> None:
        self.state = kwargs.get("state", self.state)


class _ViewFake:
    def __init__(self) -> None:
        self.chamadas: list[tuple] = []

    def popular(self, raiz, ticker, texto_vazio):
        self.chamadas.append((raiz, ticker, texto_vazio))


class _TreeFake:
    def __init__(self) -> None:
        self.itens: dict[str, dict] = {}
        self._columns: dict[str, dict] = {}
        self._contador = 0

    def get_children(self, iid: str = "") -> tuple:
        if not iid:
            return tuple(k for k, v in self.itens.items() if v["pai"] == "")
        return tuple(k for k, v in self.itens.items() if v["pai"] == iid)

    def insert(self, pai: str, index: str, **kwargs: object) -> str:
        iid = kwargs.get("iid")
        if not iid:
            self._contador += 1
            iid = f"i{self._contador}"
        self.itens[str(iid)] = {
            "pai": pai,
            "text": kwargs.get("text"),
            "tags": kwargs.get("tags", ()),
            "open": kwargs.get("open", False),
        }
        return str(iid)

    def delete(self, iid: str) -> None:
        for filho in self.get_children(iid):
            self.delete(filho)
        self.itens.pop(iid, None)

    def item(self, iid: str, **kwargs: object) -> dict:
        self.itens[iid].update(kwargs)
        return self.itens[iid]

    def column(self, iid: str, **kwargs: object) -> dict:
        self._columns[iid] = kwargs
        return kwargs

    def selection(self) -> tuple:
        return tuple(getattr(self, "selecionados", ()))


def _mapa() -> MapaMental:
    evidencia = Evidencia(
        id_fonte="doc-1",
        titulo="Fato",
        caminho_ou_url="fato.pdf",
        data="2026-12-01",
    )
    return MapaMental(
        ticker="PETR4",
        atualizado_em="2026-12-18T10:00:00",
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato relevante",
                texto="Descrição.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                confianca=0.9,
                materialidade=Materialidade.ALTA,
                horizonte=Horizonte.IMEDIATO,
                evidencias=(evidencia,),
            ),
        ),
    )


def _panel(store: _Store, *, ia: bool = True) -> tuple[MapaMentalPanel, _ViewFake]:
    painel = object.__new__(MapaMentalPanel)
    painel._store = store
    painel._ticker = None
    painel._mapa_markdown = ""
    painel._atualizando = False
    painel._llm_available = lambda: ia
    painel._atualizar_btn = _Botao()
    painel._copiar_btn = _Botao()
    painel._view = _ViewFake()
    painel._update_callback = MagicMock()
    painel._copy_callback = MagicMock()
    return painel, painel._view


def test_carregar_ticker_com_mapa_e_sem_mapa_nao_usa_ia() -> None:
    store = _Store({"PETR4": _mapa()})
    painel, view = _panel(store)
    painel.carregar("petr4")
    assert view.chamadas[-1][0] is not None
    assert view.chamadas[-1][1] == "PETR4"
    assert painel.texto_markdown().startswith("# Mapa Mental — PETR4")
    assert painel.atualizar_habilitado() is True
    assert painel.copiar_habilitado() is True
    assert painel._atualizar_btn.state == "normal"
    assert painel._copiar_btn.state == "normal"
    painel.carregar("VALE3")
    assert view.chamadas[-1][0] is None
    assert view.chamadas[-1][2] == TEXTO_SEM_MAPA
    assert painel.texto_markdown() == ""
    assert painel.copiar_habilitado() is False
    assert painel._copiar_btn.state == "disabled"


def test_botao_atualizar_desabilitado_sem_ia_e_durante_job() -> None:
    painel, _ = _panel(_Store({"PETR4": _mapa()}), ia=False)
    painel.carregar("PETR4")
    assert painel.atualizar_habilitado() is False
    assert painel._atualizar_btn.state == "disabled"
    assert painel._copiar_btn.state == "normal"
    painel._llm_available = lambda: True
    painel.carregar("PETR4")
    assert painel.atualizar_habilitado() is True
    painel.definir_atualizando(True)
    assert painel.atualizar_habilitado() is False
    assert painel._atualizar_btn.state == "disabled"


def test_ticker_none_gera_orientacao_e_botoes_desabilitados() -> None:
    painel, view = _panel(_Store())
    painel.carregar(None)
    assert view.chamadas[-1][1] is None
    assert painel.atualizar_habilitado() is False
    assert painel.copiar_habilitado() is False


def test_callbacks_de_atualizar_e_copiar() -> None:
    painel, _ = _panel(_Store({"PETR4": _mapa()}))
    painel.carregar("PETR4")
    painel._on_atualizar()
    painel._update_callback.assert_called_once()
    painel._on_copiar()
    painel._copy_callback.assert_called_once_with(painel.texto_markdown())


def test_treeview_popula_raiz_grupos_e_orientacao() -> None:
    arvore = derivar_arvore(_mapa())
    view = object.__new__(MapaMentalTreeView)
    view.tree = _TreeFake()
    view._configurar_tags = lambda: None
    view.popular(arvore, "PETR4", TEXTO_SEM_MAPA)
    assert view.tree.itens["root"]["text"] == "PETR4"
    grupos = view.tree.get_children("root")
    assert len(grupos) == len(GrupoMapa.valores())
    assert view.tree.itens[grupos[0]]["text"] == "Empresa e contexto"
    assert any(
        item["text"] == "Fato relevante"
        for item in view.tree.itens.values()
    )
    assert not any(
        item["text"] in {"Descrição", "Premissas", "Evidências", "Conexões"}
        for item in view.tree.itens.values()
    )
    assert any("Descrição." in detalhe for detalhe in view._detalhes.values())
    assert "root" in view._detalhes
    view.expandir_tudo()
    for iid, item in view.tree.itens.items():
        if view.tree.get_children(iid):
            assert item["open"] is True


def test_treeview_estado_vazio_sem_mapa() -> None:
    view = object.__new__(MapaMentalTreeView)
    view.tree = _TreeFake()
    view._configurar_tags = lambda: None
    view.popular(None, "PETR4", TEXTO_SEM_MAPA)
    assert view.tree.itens["root"]["text"] == "PETR4"
    assert view.tree.itens["orientacao"]["text"] == TEXTO_SEM_MAPA
    assert view.tree.itens["orientacao"]["tags"] == ("orientacao",)


def test_registro_da_subaba_apos_documentos_e_orientacao() -> None:
    from flowscope.presentation.gui.app_tabs import (
        ENABLED_TABS,
        TAB_CONFIGS,
        TAB_CONTENT,
    )

    nomes = [nome for nome, *_ in TAB_CONFIGS]
    assert nomes.index("Mapa Mental") == nomes.index("Documentos") + 1
    assert "Mapa Mental" in ENABLED_TABS
    conteudo = TAB_CONTENT[("Análise do Ticker", "Mapa Mental")]
    assert "Mapa Mental" in conteudo[0]
    texto = "".join(parte for parte, _ in conteudo[1])
    assert "Atualizar mapa" in texto
    assert "Copiar mapa" in texto


def test_integracao_com_acoes_de_aba_e_copia_global() -> None:
    from unittest.mock import MagicMock

    from flowscope.presentation.gui.app_csv import CsvMixin
    from flowscope.presentation.gui.app_tab_actions import TabActionsMixin

    class _Host(TabActionsMixin, CsvMixin):
        def __init__(self) -> None:
            self._copy_data_btn = _Botao()
            self._prefs = {}
            self._button_states = None
            self._current_data = None
            self._mapa_mental_panel = MagicMock()
            self._mapa_mental_adapters = MagicMock()
            self._current_tabs = lambda: ("Análise do Ticker", "Mapa Mental")

        def _ticker_apresentado(self):
            return "PETR4"

        def _ticker_list(self):
            return MagicMock()

    host = _Host()
    host._sync_copy_button_for_tab("Análise do Ticker", "Mapa Mental")
    assert host._copy_data_btn.state == "disabled"
    assert host._deve_atualizar(host._mapa_mental_panel) is True
    assert host._texto_para_copiar() == ""
    host._sync_copy_button_for_tab("Análise do Ticker", "Documentos")
    assert host._copy_data_btn.state == "normal"


def test_documentos_e_resumir_pendentes_nao_tem_vinculo_com_mapa_mental() -> None:
    import inspect

    from flowscope.presentation.gui.app_resumos_actions import ResumosActionsMixin
    from flowscope.presentation.gui.charts.document_tree_view import (
        RAMO_DOCUMENTOS,
    )

    assert RAMO_DOCUMENTOS == "Documentos"
    fonte = inspect.getsource(ResumosActionsMixin).lower()
    assert "_atualizar_mapa_mental" not in fonte
    assert "mapa mental" not in fonte


def test_treeview_configura_scroll_horizontal_e_largura_da_coluna() -> None:
    from unittest.mock import MagicMock, patch

    from flowscope.presentation.gui.charts import mapa_mental_tree_view as mod

    frame = MagicMock()
    tree = MagicMock()
    tree.cget.return_value = "TkDefaultFont"
    scrollbars: list[dict] = []

    def criar_scrollbar(parent, **kwargs):
        scrollbars.append(kwargs)
        return MagicMock()

    detalhe = MagicMock()
    detalhes_criados: list[dict] = []

    def criar_detalhe(parent, **kwargs):
        detalhes_criados.append(kwargs)
        return detalhe

    with patch.object(mod.tk, "Frame", return_value=frame), patch.object(
        mod.tk, "PanedWindow", return_value=MagicMock()
    ), patch.object(mod.ttk, "Treeview", return_value=tree), patch.object(
        mod, "ReadonlyText", side_effect=criar_detalhe
    ), patch.object(mod.ttk, "Scrollbar", side_effect=criar_scrollbar):
        view = mod.MapaMentalTreeView(frame)

    assert any(
        sb.get("orient") == mod.tk.HORIZONTAL for sb in scrollbars
    )
    assert tree.configure.called
    kwargs = tree.configure.call_args.kwargs
    assert "xscrollcommand" in kwargs and "yscrollcommand" in kwargs
    assert detalhes_criados[0]["wrap"] == mod.tk.WORD

    view.tree = _TreeFake()
    view._fonte = None
    view._medir_texto = lambda texto: len(texto) * 7  # type: ignore[method-assign]
    view.popular(derivar_arvore(_mapa()), "PETR4", TEXTO_SEM_MAPA)
    assert view.tree._columns["#0"]["width"] >= 240
    assert view.tree._columns["#0"]["minwidth"] == view.tree._columns["#0"]["width"]
    assert view.tree._columns["#0"]["stretch"] is True


def test_calcular_largura_arvore_considera_texto_e_profundidade() -> None:
    from flowscope.presentation.gui.charts.mapa_mental_tree_view import (
        calcular_largura_arvore,
    )

    largura = calcular_largura_arvore(
        [("curto", 0), ("texto muito longo", 3)],
        lambda texto: len(texto) * 10,
        indentacao=20,
        margem=40,
        minimo=100,
    )
    assert largura == len("texto muito longo") * 10 + 3 * 20 + 40
    assert calcular_largura_arvore([], lambda t: 0, minimo=100) == 100


def test_treeview_mostra_detalhe_completo_da_folha_selecionada() -> None:
    class _DetalheFake:
        def __init__(self) -> None:
            self.texto = ""

        def delete(self, inicio: str, fim: str) -> None:
            del inicio, fim
            self.texto = ""

        def insert(self, indice: str, texto: str) -> None:
            del indice
            self.texto = texto

        def see(self, indice: str) -> None:
            del indice

        def get(self, inicio: str, fim: str) -> str:
            del inicio, fim
            return self.texto

    mapa = MapaMental(
        ticker="PETR4",
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato relevante",
                texto="Texto longo da descrição " * 20,
                evidencias=(
                    Evidencia(
                        id_fonte="doc-1",
                        titulo="Fato",
                        caminho_ou_url="fato.pdf",
                        data="2026-12-01",
                        trecho="Trecho completo da evidência",
                    ),
                ),
            ),
        ),
    )
    view = object.__new__(MapaMentalTreeView)
    view.tree = _TreeFake()
    view._detalhe = _DetalheFake()
    view._configurar_tags = lambda: None
    view.popular(derivar_arvore(mapa), "PETR4", TEXTO_SEM_MAPA)

    assert not any(
        item["text"] in {"Descrição", "Premissas", "Evidências", "Conexões"}
        for item in view.tree.itens.values()
    )
    folha_iid = next(
        iid
        for iid, item in view.tree.itens.items()
        if item["text"] == "Fato relevante"
    )
    view.tree.selecionados = (folha_iid,)
    view._on_select()
    detalhe_folha = view.texto_detalhe()
    assert detalhe_folha.startswith("### Fato relevante")
    assert "Texto longo da descrição " * 20 in detalhe_folha
    assert "Trecho completo da evidência" in detalhe_folha

    grupo_iid = view.tree.itens[folha_iid]["pai"]
    view.tree.selecionados = (grupo_iid,)
    view._on_select()
    detalhe_grupo = view.texto_detalhe()
    assert detalhe_grupo.startswith("## Fatos relevantes")
    assert "### Fato relevante" in detalhe_grupo

    view.tree.selecionados = ("root",)
    view._on_select()
    assert "# Mapa Mental — PETR4" in view.texto_detalhe()
    assert "### Fato relevante" in view.texto_detalhe()
