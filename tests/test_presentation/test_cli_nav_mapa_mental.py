"""Testes do ramo /mapa-mental no núcleo de navegação do CLI/MCP."""

from pathlib import Path

from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.domain.mapa_mental import (
    Classificacao,
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.mind_map_store import JsonMindMapStore
from flowscope.presentation import cli


def test_montar_core_navegacao_inclui_mapa_em_cache(tmp_path: Path, monkeypatch) -> None:
    store = JsonMindMapStore(tmp_path)
    store.salvar(
        MapaMental(
            ticker="PETR4",
            elementos=(
                ElementoMapa(
                    id="e1",
                    grupo=GrupoMapa.FATOS_RELEVANTES,
                    titulo="Fato",
                    texto="Descrição.",
                    classificacao=Classificacao.FATO_DOCUMENTADO,
                    evidencias=(Evidencia(id_fonte="doc-1"),),
                ),
            ),
        )
    )
    nucleo = __import__(
        "flowscope.presentation.composicao", fromlist=["montar_nucleo"]
    ).montar_nucleo(CacheManager(cache_dir=tmp_path))
    monkeypatch.setattr(
        "flowscope.presentation.composicao.montar_nucleo", lambda: nucleo
    )
    monkeypatch.setattr(cli, "_watchlist_config", lambda: ["PETR4"])
    core = cli.montar_core_navegacao()
    assert core.executar("existe", {"caminho": "/mapa-mental/PETR4"}).dados is True
    assert (
        core.executar(
            "existe",
            {
                "caminho": (
                    "/mapa-mental/PETR4/grupos/fatos-relevantes/"
                    "elementos/e1/conteudo"
                )
            },
        ).dados
        is True
    )
