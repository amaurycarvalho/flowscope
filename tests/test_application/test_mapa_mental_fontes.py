"""Testes da coleta de fontes e da triagem de notícias do mapa mental."""

from datetime import date
from pathlib import Path

from flowscope.application.mapa_mental.fontes import (
    ColetorFontesMapa,
    _menciona_ticker,
)
from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.triagem import triar_noticias
from flowscope.domain.documents import (
    AnoDocumentos,
    CatalogoTicker,
    CategoriaDocumentos,
    DocumentoArquivo,
    MesDocumentos,
)
from flowscope.domain.llm import LLMResposta
from flowscope.domain.mapa_mental import TriagemNoticia
from flowscope.domain.noticias import NoticiaArquivo


class _TextoStore:
    def __init__(self, textos: dict[tuple[str, str], str] | None = None) -> None:
        self._itens = textos or {}

    def obter(self, ticker: str, chave: str) -> str | None:
        return self._itens.get((ticker, chave))


class _Consultar:
    def __init__(self, arquivos: list[DocumentoArquivo]) -> None:
        self.arquivos = arquivos

    def executar(self, ticker: str) -> CatalogoTicker:
        por_mes: dict[tuple[int, int], list[DocumentoArquivo]] = {}
        for arquivo in self.arquivos:
            por_mes.setdefault((arquivo.ano, arquivo.mes), []).append(arquivo)
        anos = []
        for (ano, mes), itens in sorted(por_mes.items(), reverse=True):
            cats = [CategoriaDocumentos("Documentos", tuple(itens))]
            anos.append(AnoDocumentos(ano, (MesDocumentos(mes, tuple(cats)),)))
        return CatalogoTicker(ticker, tuple(anos))


class _NoticiasCatalog:
    def __init__(
        self,
        arquivos: list[NoticiaArquivo],
        text_store: _TextoStore | None = None,
    ) -> None:
        self._arquivos = arquivos
        self.text_store = text_store or _TextoStore()

    def arquivos(self) -> list[NoticiaArquivo]:
        return list(self._arquivos)

    def chave(self, arquivo: NoticiaArquivo) -> str:
        return Path(arquivo.caminho).name


class _LLMFake:
    def __init__(self, respostas: list[str]) -> None:
        self.respostas = list(respostas)
        self.chamadas: list[dict] = []

    def complete(self, messages: list[dict], system_prompt: str | None = None) -> LLMResposta:
        self.chamadas.append({"messages": messages, "system": system_prompt})
        texto = self.respostas.pop(0) if self.respostas else "{}"
        return LLMResposta(texto=texto)


def _doc(
    ticker: str = "PETR4",
    nome: str = "fato.pdf",
    curto: str | None = "Resumo curto.",
    longo: str | None = "Resumo longo da empresa.",
) -> DocumentoArquivo:
    return DocumentoArquivo(
        ticker=ticker,
        ano=2026,
        mes=12,
        categoria="Fato Relevante",
        nome=nome,
        tipo="pdf",
        caminho=Path(f"/cache/documentos-relevantes/{ticker}/2026/12/fato/{nome}"),
        short_summary=curto,
        long_summary=longo,
    )


def _noticia(
    nome: str = "Notícia PETR4",
    mes: int = 12,
    curto: str | None = None,
    longo: str | None = None,
    caminho: str = "/cache/noticias/2026/12/a.html",
) -> NoticiaArquivo:
    return NoticiaArquivo(
        ticker="NOTICIAS",
        ano=2026,
        mes=mes,
        categoria="Geral",
        nome=nome,
        tipo="html",
        caminho=Path(caminho),
        short_summary=curto,
        long_summary=longo,
        url="https://exemplo/noticia",
        data_publicacao="2026-12-01",
        secao="Geral",
    )


def test_coleta_documentos_usa_resumo_ou_texto_em_cache(tmp_path: Path) -> None:
    doc_com_resumo = _doc(nome="a.pdf")
    doc_sem_resumo = _doc(nome="b.pdf", curto=None, longo=None)
    doc_vazio = _doc(nome="c.pdf", curto=None, longo=None)
    base = Path("/cache/documentos-relevantes/PETR4/2026/12/fato")
    store = _TextoStore({("PETR4", "b.pdf"): "Texto extraído"})
    coletor = ColetorFontesMapa(
        consultar_catalogo=_Consultar([doc_com_resumo, doc_sem_resumo, doc_vazio]),
        base_dir=base,
        text_store=store,
    )
    fontes = coletor.coletar_documentos("petr4")
    assert [f.chave for f in fontes] == ["a.pdf", "b.pdf"]
    assert fontes[0].tipo == "documento"
    assert "Resumo longo" in fontes[0].conteudo
    assert fontes[1].conteudo == "Texto extraído"
    assert all(len(f.hash) == 64 for f in fontes)
    assert fontes[0].data == "2026-12"


def test_coleta_documentos_respeita_limite() -> None:
    docs = [_doc(nome=f"a{i}.pdf") for i in range(5)]
    coletor = ColetorFontesMapa(
        consultar_catalogo=_Consultar(docs),
        base_dir=Path("/cache"),
        text_store=_TextoStore(),
        max_fontes=2,
    )
    assert len(coletor.coletar_documentos("PETR4")) == 2


def test_coleta_noticias_prefiltra_por_ticker_em_titulo_resumo_ou_texto() -> None:
    n_titulo = _noticia(nome="Fato da PETR4", caminho="/c/1.html")
    n_resumo = _noticia(
        nome="Notícia",
        curto="A petr4 anunciou resultados.",
        caminho="/c/2.html",
    )
    n_texto = _noticia(nome="Outra", caminho="/c/3.html")
    n_irrelevante = _noticia(
        nome="Notícia sem relação",
        curto="Outra empresa.",
        caminho="/c/4.html",
    )
    store = _TextoStore({("NOTICIAS", "3.html"): "Menciona PETR4 no corpo."})
    catalogo = _NoticiasCatalog(
        [n_titulo, n_resumo, n_texto, n_irrelevante], store
    )
    coletor = ColetorFontesMapa(
        noticias_catalogo=catalogo,
        noticias_text_store=store,
    )
    candidatas = coletor.coletar_noticias_candidatas("petr4")
    assert [f.chave for f in candidatas] == ["1.html", "2.html", "3.html"]
    assert all(f.tipo == "noticia" for f in candidatas)


def test_mencao_ao_ticker_exige_token_isolado() -> None:
    assert _menciona_ticker("PETR4", "PETR4 anunciou")
    assert not _menciona_ticker("PETR4", "PETR44 anunciou")
    assert not _menciona_ticker("PETR4", "XPETR4 anunciou")


def test_triagem_seleciona_relevantes_e_ignora_irrelevantes() -> None:
    candidatas = [
        FonteColetada("a", "noticia", "A", "u", "2026", "h1", "sobre PETR4"),
        FonteColetada("b", "noticia", "B", "u", "2026", "h2", "sobre outra"),
    ]
    llm = _LLMFake(
        [
            '{"relevante": true, "motivo": "impacto"}',
            '{"relevante": false, "motivo": "sem relação"}',
        ]
    )
    selecionadas, triagens = triar_noticias(
        "PETR4",
        candidatas,
        {},
        llm,
        prompt_version="1",
        modelo="m",
        agora="2026-12-18T10:00:00",
    )
    assert [f.chave for f in selecionadas] == ["a"]
    assert {t.hash_noticia: t.relevante for t in triagens} == {"h1": True, "h2": False}
    assert len(llm.chamadas) == 2


def test_triagem_reutiliza_cache_sem_chamar_ia() -> None:
    candidata = FonteColetada("a", "noticia", "A", "u", "2026", "h1", "texto")
    cache = TriagemNoticia(hash_noticia="h1", relevante=True, motivo="ok")
    llm = _LLMFake([])
    selecionadas, triagens = triar_noticias(
        "PETR4",
        [candidata],
        {"h1": cache},
        llm,
        prompt_version="1",
        modelo="m",
        agora="2026-12-18",
    )
    assert selecionadas == [candidata]
    assert triagens == (cache,)
    assert llm.chamadas == []


def test_triagem_falha_ou_json_invalido_exclui_noticia() -> None:
    candidatas = [
        FonteColetada("a", "noticia", "A", "u", "2026", "h1", "texto"),
        FonteColetada("b", "noticia", "B", "u", "2026", "h2", "texto"),
    ]

    class _Falha(_LLMFake):
        def complete(self, messages: list[dict], system_prompt: str | None = None):
            raise RuntimeError("falha")

    selecionadas, triagens = triar_noticias(
        "PETR4",
        candidatas,
        {},
        _Falha([]),
        prompt_version="1",
        modelo="m",
        agora="2026-12-18",
    )
    assert selecionadas == []
    assert triagens == ()


def test_sem_fontes_elegiveis_retorna_listas_vazias() -> None:
    coletor = ColetorFontesMapa(
        consultar_catalogo=_Consultar([]),
        base_dir=Path("/cache"),
        text_store=_TextoStore(),
        noticias_catalogo=_NoticiasCatalog([]),
    )
    assert coletor.coletar_documentos("PETR4") == []
    assert coletor.coletar_noticias_candidatas("PETR4") == []


class _TextoStoreLote(_TextoStore):
    def __init__(self, textos_por_escopo: dict[str, dict[str, str]]) -> None:
        super().__init__()
        self._lotes = textos_por_escopo
        self.chamadas_textos: list[str] = []
        self.chamadas_obter: list[tuple[str, str]] = []

    def textos(self, ticker: str) -> dict[str, str]:
        self.chamadas_textos.append(ticker)
        return dict(self._lotes.get(ticker, {}))

    def obter(self, ticker: str, chave: str) -> str | None:
        self.chamadas_obter.append((ticker, chave))
        return super().obter(ticker, chave)


def test_documentos_leem_textos_em_lote_uma_vez() -> None:
    docs = [_doc(nome="a.pdf", curto=None, longo=None), _doc(nome="b.pdf")]
    store = _TextoStoreLote({"PETR4": {"a.pdf": "Texto A"}})
    coletor = ColetorFontesMapa(
        consultar_catalogo=_Consultar(docs),
        base_dir=Path("/cache/documentos-relevantes/PETR4/2026/12/fato"),
        text_store=store,
    )
    fontes = coletor.coletar_documentos("PETR4")
    assert [f.chave for f in fontes] == ["a.pdf", "b.pdf"]
    assert store.chamadas_textos == ["PETR4"]
    assert store.chamadas_obter == []


def test_noticias_leem_textos_em_lote_uma_vez() -> None:
    noticias = [
        _noticia(nome="Outra", caminho="/c/1.html"),
        _noticia(nome="Outra 2", caminho="/c/2.html"),
    ]
    store = _TextoStoreLote(
        {"NOTICIAS": {"1.html": "Nada", "2.html": "Menciona PETR4"}}
    )
    catalogo = _NoticiasCatalog(noticias, store)
    coletor = ColetorFontesMapa(
        noticias_catalogo=catalogo, noticias_text_store=store
    )
    candidatas = coletor.coletar_noticias_candidatas("PETR4")
    assert [f.chave for f in candidatas] == ["2.html"]
    assert store.chamadas_textos == ["NOTICIAS"]
    assert store.chamadas_obter == []


def test_coleta_e_triagem_reportam_progresso() -> None:
    docs = [_doc()]
    progresso_docs: list[str] = []
    coletor = ColetorFontesMapa(
        consultar_catalogo=_Consultar(docs),
        base_dir=Path("/cache/documentos-relevantes/PETR4/2026/12/fato"),
        text_store=_TextoStore(),
        noticias_catalogo=_NoticiasCatalog(
            [_noticia(nome="PETR4 anuncia fato", caminho="/c/1.html")]
        ),
    )
    coletor.coletar_documentos("PETR4", progress=progresso_docs.append)
    assert any("catálogo de documentos" in msg for msg in progresso_docs)
    assert any("Documentos elegíveis" in msg for msg in progresso_docs)
    progresso_noticias: list[str] = []
    candidatas = coletor.coletar_noticias_candidatas(
        "PETR4", progress=progresso_noticias.append
    )
    assert any("catálogo de notícias" in msg for msg in progresso_noticias)
    assert any("Filtrando" in msg for msg in progresso_noticias)
    progresso_triagem: list[str] = []
    triar_noticias(
        "PETR4",
        candidatas,
        {},
        _LLMFake(['{"relevante": true, "motivo": "ok"}']),
        prompt_version="1",
        modelo="m",
        agora="2026-12-18",
        progress=progresso_triagem.append,
    )
    assert progresso_triagem == ["Triagem de notícias (1/1)"]
