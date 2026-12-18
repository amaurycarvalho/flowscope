"""Testes do store JSON do mapa mental."""

import json
from pathlib import Path

from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    Evidencia,
    EvolucaoMapa,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
    TriagemNoticia,
    UnidadeInvestigacao,
)
from flowscope.infrastructure.mind_map_store import (
    DIRETORIO_MIND_MAPS,
    JsonMindMapStore,
)


def _mapa(ticker: str = "PETR4") -> MapaMental:
    evidencia = Evidencia(
        id_fonte="doc-1",
        tipo_fonte="documento",
        titulo="Fato",
        caminho_ou_url="fato.pdf",
        data="2026-12-01",
        trecho="trecho",
    )
    return MapaMental(
        ticker=ticker,
        prompt_version="1",
        modelo="modelo-a",
        criado_em="2026-12-18T10:00:00",
        atualizado_em="2026-12-18T10:05:00",
        fontes=(
            FonteMapa(
                chave="doc-1",
                tipo="documento",
                titulo="Fato",
                caminho="fato.pdf",
                data="2026-12-01",
                hash="abc",
                processado_em="2026-12-18T10:01:00",
            ),
        ),
        triagem_noticias=(
            TriagemNoticia(
                hash_noticia="h1",
                relevante=True,
                motivo="menciona ticker",
                triado_em="2026-12-18T10:02:00",
                prompt_version="1",
                modelo="modelo-a",
            ),
        ),
        investigacao=(
            UnidadeInvestigacao(
                id="u1",
                id_fonte="doc-1",
                hash_fonte="abc",
                pergunta="O que houve?",
                resposta="Fato relevante.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                certeza=Certeza.CONFIRMADA,
                evidencias=(evidencia,),
                lacunas=("lacuna",),
                novas_perguntas=("nova?",),
                rodada=1,
            ),
        ),
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                subgrupo="fato",
                titulo="Fato",
                texto="Descrição",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                confianca=0.9,
                materialidade=Materialidade.ALTA,
                horizonte=Horizonte.IMEDIATO,
                evidencias=(evidencia,),
                premissas=("premissa",),
                condicoes_invalidacao=("condicao",),
                tags=("tag",),
                atualizado_em="2026-12-18",
            ),
        ),
        relacoes=(
            RelacaoMapa(
                id="r1",
                origem_id="e1",
                destino_id="e1",
                tipo=TipoRelacao.CAUSAL,
                sentido="positivo",
                descricao="descricao",
                certeza=Certeza.PROVAVEL,
                evidencias=(evidencia,),
            ),
        ),
        questoes_abertas=("Aberta?",),
        evolucao=(
            EvolucaoMapa(
                data="2026-12-18",
                elemento_id="e1",
                interpretacao_anterior="antes",
                nova_evidencia="agora",
                motivo="nova fonte",
            ),
        ),
    )


def test_salvar_e_obter_round_trip(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    mapa = _mapa()
    store.salvar(mapa)
    caminho = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
    assert caminho.is_file()
    assert caminho == store.caminho("petr4")
    lido = store.obter("PETR4")
    assert lido == mapa


def test_sobrescrita_atualiza_conteudo(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    atualizado = _mapa().__class__(
        **{**_mapa().__dict__, "modelo": "modelo-b"}
    )
    store.salvar(atualizado)
    assert store.obter("PETR4").modelo == "modelo-b"


def test_ausente_retorna_none(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    assert store.obter("PETR4") is None


def test_leitura_tolera_json_invalido(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    caminho = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
    caminho.parent.mkdir(parents=True)
    caminho.write_text("{invalido", encoding="utf-8")
    assert store.obter("PETR4") is None
    assert store.tickers() == []


def test_leitura_tolera_schema_desconhecido_e_campos_invalidos(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    caminho = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
    caminho.parent.mkdir(parents=True)
    caminho.write_text(
        json.dumps({"schema_version": 99, "ticker": "PETR4"}), encoding="utf-8"
    )
    assert store.obter("PETR4") is None
    caminho.write_text(
        json.dumps({"schema_version": 1, "ticker": "", "mapa": []}),
        encoding="utf-8",
    )
    assert store.obter("PETR4") is None


def test_tickers_e_paths_omitem_corrompidos(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa("PETR4"))
    store.salvar(_mapa("VALE3"))
    corrompido = tmp_path / DIRETORIO_MIND_MAPS / "RUIM.json"
    corrompido.write_text("{", encoding="utf-8")
    assert store.tickers() == ["PETR4", "VALE3"]
    assert [p.stem for p in store.paths()] == ["PETR4", "RUIM", "VALE3"]


def test_obter_nao_modifica_arquivo_em_cache(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    caminho = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
    antes = caminho.read_bytes()
    assert store.obter("PETR4") is not None
    assert caminho.read_bytes() == antes
