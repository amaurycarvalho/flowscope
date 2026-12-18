"""Testes do ramo `/mapa-mental` da árvore de conhecimento."""

from pathlib import Path

from flowscope.application.chat.arvore import ArvoreConhecimento
from flowscope.application.chat.mapa_mental import FonteMapaMental, caminhos_mapa
from flowscope.application.chat.manifesto import montar_manifesto
from flowscope.application.chat.montar import MontarArvore
from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    Evidencia,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
)
from flowscope.presentation.gui.chat.chat_panel import ChatPanel
from flowscope.infrastructure.mind_map_store import JsonMindMapStore


def _mapa(ticker: str = "PETR4") -> MapaMental:
    evidencia = Evidencia(
        id_fonte="doc-1",
        tipo_fonte="documento",
        titulo="Fato Relevante",
        caminho_ou_url="fato.pdf",
        data="2026-12-01",
        trecho="investimento aprovado",
    )
    return MapaMental(
        ticker=ticker,
        atualizado_em="2026-12-18T10:00:00",
        criado_em="2026-12-17T10:00:00",
        modelo="modelo-x",
        prompt_version="1",
        fontes=(
            FonteMapa(
                chave="doc-1",
                tipo="documento",
                titulo="Fato Relevante",
                caminho="fato.pdf",
                data="2026-12-01",
                hash="h1",
            ),
        ),
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Investimento aprovado",
                texto="A companhia aprovou investimento.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                confianca=0.9,
                materialidade=Materialidade.ALTA,
                horizonte=Horizonte.IMEDIATO,
                evidencias=(evidencia,),
                premissas=("Conselho aprovou",),
            ),
            ElementoMapa(
                id="e2",
                grupo=GrupoMapa.RISCOS_E_AMEACAS,
                titulo="Risco de execução",
                texto="Execução pode atrasar.",
                classificacao=Classificacao.HIPOTESE,
                confianca=0.4,
                evidencias=(evidencia,),
            ),
        ),
        relacoes=(
            RelacaoMapa(
                id="r1",
                origem_id="e1",
                destino_id="e2",
                tipo=TipoRelacao.CAUSAL,
                descricao="Investimento pode gerar risco",
                certeza=Certeza.HIPOTETICA,
                evidencias=(evidencia,),
            ),
        ),
        questoes_abertas=("Qual o prazo de execução?",),
    )


def _arvore(store: JsonMindMapStore) -> ArvoreConhecimento:
    ramo = FonteMapaMental(store).construir()
    assert ramo is not None
    return ArvoreConhecimento(ramo)


def test_ramo_expoe_estrutura_e_campos_do_mapa(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    arvore = _arvore(store)
    assert arvore.existe("/mapa-mental/PETR4")
    assert arvore.existe("/mapa-mental/PETR4/meta")
    assert arvore.existe("/mapa-mental/PETR4/indice")
    base = "/mapa-mental/PETR4/grupos/fatos-relevantes/elementos/e1"
    assert arvore.existe(base)
    assert arvore.existe(f"{base}/conteudo")
    assert arvore.existe(f"{base}/evidencias")
    assert arvore.existe(f"{base}/premissas")
    assert arvore.existe(f"{base}/relacoes")
    conteudo = arvore.obter(f"{base}/conteudo")
    assert "fato_documentado" in conteudo
    assert "0.90" in conteudo
    assert "Conselho aprovou" in arvore.obter(f"{base}/premissas")
    assert "doc-1" in arvore.obter(f"{base}/evidencias")
    assert "e1 -> e2" in arvore.obter(f"{base}/relacoes")
    assert arvore.existe("/mapa-mental/PETR4/relacoes/r1")
    assert arvore.existe("/mapa-mental/PETR4/questoes-em-aberto/q-1")
    assert "Qual o prazo" in arvore.obter(
        "/mapa-mental/PETR4/questoes-em-aberto/q-1"
    )


def test_ramo_omite_ticker_sem_mapa_ou_corrompido(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    assert FonteMapaMental(store).construir() is None
    caminho = store.caminho("RUIM")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("{", encoding="utf-8")
    store.salvar(_mapa("PETR4"))
    ramo = FonteMapaMental(store).construir()
    assert ramo is not None
    assert [filho.nome for filho in ramo.filhos] == ["PETR4"]


def test_busca_deterministica_encontra_classificacao_texto_e_evidencia(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    arvore = _arvore(store)
    resultado = arvore.buscar_pagina(
        "/mapa-mental", __import__("re").compile("fato_documentado")
    )[0]
    assert any(
        "classificacao" == item["campo"] for item in resultado["resultados"]
    )
    resultado = arvore.buscar_pagina(
        "/mapa-mental", __import__("re").compile("doc-1")
    )[0]
    assert resultado["resultados"]
    resultado = arvore.buscar_pagina(
        "/mapa-mental", __import__("re").compile("investimento aprovado")
    )[0]
    assert resultado["resultados"]


def test_manifesto_anuncia_mapa_quando_presente_e_omite_quando_ausente(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    vazio = MontarArvore([FonteMapaMental(store)]).montar()
    manifesto_vazio = montar_manifesto(vazio)
    assert "/mapa-mental" not in manifesto_vazio

    store.salvar(_mapa())
    arvore = MontarArvore([FonteMapaMental(store)]).montar()
    manifesto = montar_manifesto(arvore)
    assert "/mapa-mental" in manifesto
    assert "/mapa-mental/<ticker>/meta" in manifesto
    assert "mapas_mentais: PETR4" in manifesto
    assert "Preserve a classificação" in manifesto
    assert len(manifesto) <= 20000
    assert montar_manifesto(arvore) == manifesto


def test_manifesto_nao_infla_metadados_do_mapa(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    mapa = _mapa()
    muitos = tuple(
        ElementoMapa(
            id=f"e{i}",
            grupo=GrupoMapa.FATOS_RELEVANTES,
            titulo="Título " + "x" * 100,
            texto="Texto " + "y" * 100,
            evidencias=mapa.elementos[0].evidencias,
        )
        for i in range(30)
    )
    mapa = MapaMental(
        ticker="PETR4",
        elementos=muitos,
        fontes=mapa.fontes,
    )
    store.salvar(mapa)
    arvore = MontarArvore([FonteMapaMental(store)]).montar()
    manifesto = montar_manifesto(arvore)
    assert "- /mapa-mental/PETR4/grupos/fatos-relevantes/elementos/e0" not in manifesto


def test_assinatura_do_chat_inclui_paths_do_mapa(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    painel = object.__new__(ChatPanel)
    from flowscope.application.chat.manifesto import assinatura_estado

    caminhos = caminhos_mapa(store.paths)
    assert caminhos == store.paths()
    assinatura = assinatura_estado(caminhos, ["PETR4"])
    assert assinatura != assinatura_estado([], ["PETR4"])


def test_chat_nao_gera_mapa_ao_navegar(tmp_path: Path) -> None:
    class _StoreSemEscrita(JsonMindMapStore):
        def salvar(self, mapa):  # pragma: no cover - não deve ser chamado
            raise AssertionError("salvar não deve ser chamado pelo chat")

    store = _StoreSemEscrita(tmp_path)
    store.salvar = lambda mapa: (_ for _ in ()).throw(AssertionError("salvar"))  # type: ignore[method-assign]
    caminho = store.caminho("PETR4")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    import json

    from flowscope.infrastructure.mind_map_store import _mapa_para_dict

    caminho.write_text(json.dumps(_mapa_para_dict(_mapa())), encoding="utf-8")
    arvore = _arvore(store)
    arvore.obter("/mapa-mental/PETR4/meta")
