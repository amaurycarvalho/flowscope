"""Testes headless do snapshot, visibilidade e worker de busca da árvore."""

from types import SimpleNamespace

import pytest

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.application.chat.seguranca_regex import BuscaRegex, TimeoutRegex
from flowscope.application.documentos.busca import (
    TempoBuscaExcedido,
    validar_consulta,
)
from flowscope.domain.documents import DocumentoArquivo
from flowscope.presentation.gui.charts.busca_arvore import (
    CasamentoBusca,
    NoBusca,
    calcular_visiveis,
    capturar_nos_busca,
    executar_busca_arvore,
)


class FakeTree:
    """Árvore mínima com a interface usada pelo snapshot."""

    def __init__(self, itens: dict[str, dict]) -> None:
        self._itens = itens

    def get_children(self, iid: str) -> tuple[str, ...]:
        return tuple(self._itens.get(iid, {}).get("children", ()))

    def item(self, iid: str, option: str) -> object:
        return self._itens[iid][option]


def _arquivo(nome: str, ticker: str = "PETR4", **kwargs) -> DocumentoArquivo:
    return DocumentoArquivo(
        ticker=ticker,
        ano=2024,
        mes=1,
        categoria="Fato Relevante",
        nome=nome,
        tipo="pdf",
        caminho=f"/tmp/{ticker}/{nome}",
        **kwargs,
    )


def _view_com_arvore() -> object:
    tree = FakeTree(
        {
            "": {"children": ("r",)},
            "r": {"text": "Raiz", "open": True, "children": ("g1", "g2")},
            "g1": {"text": "2024", "open": True, "children": ("a",)},
            "g2": {"text": "2025", "open": False, "children": ("b",)},
            "a": {"text": "A.pdf", "open": False, "children": ()},
            "b": {"text": "B.pdf", "open": False, "children": ()},
        }
    )
    return SimpleNamespace(
        tree=tree,
        itens={
            "a": _arquivo("A.pdf", short_summary="Resumo curto A", long_summary="Longo A"),
            "b": _arquivo("B.pdf", short_summary="Outro"),
        },
        grupos={
            "r": SimpleNamespace(texto=None),
            "g1": SimpleNamespace(texto="Texto do grupo 2024"),
            "g2": SimpleNamespace(texto=None),
        },
        guidances={},
        por_caminho={},
    )


class TestCapturarNos:
    """Construção do snapshot a partir da árvore e dos mapas."""

    def test_captura_estrutura_rotulos_e_textos(self) -> None:
        view = _view_com_arvore()
        nos = capturar_nos_busca(view, chave_arquivo=lambda a: f"chave/{a.nome}")
        por_iid = {no.iid: no for no in nos}

        assert [no.iid for no in nos] == ["r", "g1", "a", "g2", "b"]
        assert por_iid["r"].grupo is True
        assert por_iid["g1"].aberto is True
        assert por_iid["g1"].textos == ("Texto do grupo 2024",)
        assert por_iid["a"].pai == "g1"
        assert por_iid["a"].ordem == 0
        assert por_iid["a"].escopo == "PETR4"
        assert por_iid["a"].chave == "chave/A.pdf"
        assert "Resumo curto A" in por_iid["a"].textos
        assert "Longo A" in por_iid["a"].textos

    def test_captura_guidance(self) -> None:
        tree = FakeTree(
            {
                "": {"children": ("r",)},
                "r": {"text": "Guidance", "open": False, "children": ("g",)},
                "g": {"text": "Guidance 2024", "open": False, "children": ()},
            }
        )
        view = SimpleNamespace(
            tree=tree,
            itens={},
            grupos={"r": SimpleNamespace(texto=None)},
            guidances={"g": SimpleNamespace(texto="Guidance 2024")},
            por_caminho={},
        )
        nos = capturar_nos_busca(view)
        assert nos[1].grupo is False
        assert "Guidance 2024" in nos[1].textos


class TestCalcularVisiveis:
    """Cálculo de visíveis com ancestrais e subárvore de agrupamento."""

    def _nos(self) -> tuple[NoBusca, ...]:
        return (
            NoBusca("r", "", 0, "Raiz", grupo=True),
            NoBusca("g1", "r", 0, "2024", grupo=True),
            NoBusca("a", "g1", 0, "A.pdf"),
            NoBusca("b", "g1", 1, "B.pdf"),
            NoBusca("g2", "r", 1, "2025", grupo=True),
            NoBusca("c", "g2", 0, "C.pdf"),
        )

    def test_folha_visivel_inclui_ancestrais(self) -> None:
        casamento = CasamentoBusca(correspondentes=frozenset({"a"}))
        assert calcular_visiveis(self._nos(), casamento) == frozenset(
            {"r", "g1", "a"}
        )

    def test_rotulo_de_grupo_mantem_subarvore(self) -> None:
        casamento = CasamentoBusca(
            correspondentes=frozenset({"g2"}),
            grupos_por_rotulo=frozenset({"g2"}),
        )
        assert calcular_visiveis(self._nos(), casamento) == frozenset(
            {"r", "g2", "c"}
        )

    def test_sem_correspondencia_nao_exibe_nos(self) -> None:
        assert calcular_visiveis(self._nos(), CasamentoBusca()) == frozenset()


class FakeStore:
    """Store de textos que registra chamadas e suporta lote ou fallback."""

    def __init__(self, *, lote: dict | None = None, pontual: dict | None = None) -> None:
        self._lote = lote
        self._pontual = pontual or {}
        self.chamadas_lote: list[str] = []
        self.chamadas_obter: list[tuple[str, str]] = []

    def textos(self, escopo: str) -> dict:
        self.chamadas_lote.append(escopo)
        if isinstance(self._lote, Exception):
            raise self._lote
        return (self._lote or {}).get(escopo, {})

    def obter(self, escopo: str, chave: str) -> str | None:
        self.chamadas_obter.append((escopo, chave))
        return self._pontual.get(chave)


class FakeCtx:
    """Contexto cancelável mínimo para o worker."""

    def __init__(self, *, cancelar_em: int | None = None) -> None:
        self._chamadas = 0
        self._cancelar_em = cancelar_em

    def raise_if_cancelled(self) -> None:
        self._chamadas += 1
        if self._cancelar_em is not None and self._chamadas >= self._cancelar_em:
            raise OperacaoCancelada()


class TestExecutarBuscaArvore:
    """Casamento em rótulos, textos inline, resumos e cache de textos."""

    def test_casa_rotulo_resumo_e_texto_em_cache(self) -> None:
        nos = [
            NoBusca("a", "r", 0, "A.pdf", textos=("resumo curto", "resumo longo")),
            NoBusca("b", "r", 1, "B.pdf", escopo="PETR4", chave="B"),
            NoBusca("c", "r", 2, "C.pdf", escopo="PETR4", chave="C"),
        ]
        store = FakeStore(lote={"PETR4": {"B": "texto extraído especial"}})
        casamento = executar_busca_arvore(
            validar_consulta("especial", regex=False), nos, store
        )
        assert casamento.correspondentes == frozenset({"b"})

    def test_lote_e_usado_uma_vez_por_escopo(self) -> None:
        nos = [
            NoBusca("b", "r", 0, "B.pdf", escopo="PETR4", chave="B"),
            NoBusca("c", "r", 1, "C.pdf", escopo="PETR4", chave="C"),
        ]
        store = FakeStore(lote={"PETR4": {"B": "achado", "C": "nada"}})
        casamento = executar_busca_arvore(
            validar_consulta("achado", regex=False), nos, store
        )
        assert casamento.correspondentes == frozenset({"b"})
        assert store.chamadas_lote == ["PETR4"]
        assert store.chamadas_obter == []

    def test_fallback_pontual_quando_lote_indisponivel(self) -> None:
        nos = [NoBusca("a", "r", 0, "A.pdf", escopo="PETR4", chave="A")]
        store = SimpleNamespace(obter=lambda _e, _c: "texto pontual")
        casamento = executar_busca_arvore(
            validar_consulta("pontual", regex=False), nos, store
        )
        assert casamento.correspondentes == frozenset({"a"})

    def test_falha_no_lote_cai_para_obter(self) -> None:
        nos = [NoBusca("a", "r", 0, "A.pdf", escopo="PETR4", chave="A")]
        store = FakeStore(
            lote=OSError("falhou"),
            pontual={"A": "texto alternativo"},
        )
        casamento = executar_busca_arvore(
            validar_consulta("alternativo", regex=False), nos, store
        )
        assert casamento.correspondentes == frozenset({"a"})

    def test_texto_ausente_nao_extrai_nem_casa(self) -> None:
        nos = [NoBusca("a", "r", 0, "A.pdf", escopo="PETR4", chave="A")]
        store = FakeStore(lote={})
        casamento = executar_busca_arvore(
            validar_consulta("qualquer", regex=False), nos, store
        )
        assert casamento.correspondentes == frozenset()
        assert not hasattr(store, "extrair")

    def test_grupo_por_rotulo_e_por_texto(self) -> None:
        nos = [
            NoBusca("g1", "r", 0, "2024", grupo=True, textos=("texto interno",)),
            NoBusca("g2", "r", 1, "Relatórios", grupo=True),
        ]
        por_rotulo = executar_busca_arvore(
            validar_consulta("2024", regex=False), nos, FakeStore(lote={})
        )
        assert por_rotulo.grupos_por_rotulo == frozenset({"g1"})
        por_texto = executar_busca_arvore(
            validar_consulta("interno", regex=False), nos, FakeStore(lote={})
        )
        assert por_texto.correspondentes == frozenset({"g1"})
        assert por_texto.grupos_por_rotulo == frozenset()

    def test_cancelamento_e_propagado(self) -> None:
        nos = [NoBusca("a", "r", 0, "A.pdf")]
        with pytest.raises(OperacaoCancelada):
            executar_busca_arvore(
                validar_consulta("abc", regex=False),
                nos,
                FakeStore(lote={}),
                ctx=FakeCtx(cancelar_em=1),
            )

    def test_timeout_de_regex_e_propagado(self, monkeypatch) -> None:
        def _estourar(self, texto: str) -> bool:
            raise TimeoutRegex("tempo")

        monkeypatch.setattr(BuscaRegex, "buscar", _estourar)
        with pytest.raises(TempoBuscaExcedido):
            executar_busca_arvore(
                validar_consulta("abc", regex=True),
                [NoBusca("a", "r", 0, "A.pdf")],
                FakeStore(lote={}),
            )
