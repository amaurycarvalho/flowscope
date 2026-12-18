"""Testes da exposição do ramo /mapa-mental no MCP."""

import io
import json
from pathlib import Path

from flowscope.application.chat.arvore import ArvoreConhecimento
from flowscope.application.chat.mapa_mental import FonteMapaMental
from flowscope.application.navegacao.core import NavegacaoCore
from flowscope.domain.mapa_mental import (
    Classificacao,
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
    Materialidade,
)
from flowscope.infrastructure.mind_map_store import JsonMindMapStore
from flowscope.presentation.navegacao import REVISAO_PROTOCOLO, ServidorMCP


def _mapa() -> MapaMental:
    return MapaMental(
        ticker="PETR4",
        atualizado_em="2026-12-18T10:00:00",
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato relevante",
                texto="Descrição do fato.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                materialidade=Materialidade.ALTA,
                evidencias=(
                    Evidencia(
                        id_fonte="doc-1",
                        titulo="Fato",
                        caminho_ou_url="fato.pdf",
                        data="2026-12-01",
                    ),
                ),
            ),
        ),
    )


def _core(tmp_path: Path) -> NavegacaoCore:
    store = JsonMindMapStore(tmp_path)
    ramo = FonteMapaMental(store).construir()
    if ramo is None:
        from flowscope.application.chat.arvore import no_interno

        ramo = no_interno("/", "/")
    return NavegacaoCore(ArvoreConhecimento(ramo))


def _call(core: NavegacaoCore, nome: str, arguments: dict) -> dict:
    requisicao = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": nome,
            "arguments": arguments,
            "_meta": {"protocolVersion": REVISAO_PROTOCOLO},
        },
    }
    entrada = io.StringIO(json.dumps(requisicao) + "\n")
    saida = io.StringIO()
    ServidorMCP(core, entrada=entrada, saida=saida).servir()
    return json.loads(saida.getvalue().splitlines()[0])


def test_mcp_expoe_mapa_nas_tools_existentes(tmp_path: Path) -> None:
    from flowscope.presentation.navegacao import CATALOGO

    assert not any("mapa" in tool.nome for tool in CATALOGO)
    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    core = _core(tmp_path)
    listagem = _call(core, "nav_listar", {"caminho": "/mapa-mental"})
    assert "PETR4" in json.dumps(listagem, ensure_ascii=False)
    conteudo = _call(
        core,
        "nav_obter",
        {
            "caminho": (
                "/mapa-mental/PETR4/grupos/fatos-relevantes/elementos/e1/conteudo"
            )
        },
    )
    assert "fato_documentado" in json.dumps(conteudo, ensure_ascii=False)
    assert (
        _call(core, "nav_existe", {"caminho": "/mapa-mental/PETR4"}).get("result")
        is not None
    )
    assert _call(core, "nav_contar", {"caminho": "/mapa-mental"})["result"]
    assert _call(
        core,
        "nav_buscar",
        {"caminho": "/mapa-mental", "regex": "fato_documentado"},
    )["result"]
    manifesto = _call(core, "nav_manifesto", {})
    assert "/mapa-mental" in json.dumps(manifesto, ensure_ascii=False)


def test_mcp_sem_cache_omite_ramo_e_nao_gera(tmp_path: Path) -> None:
    core = _core(tmp_path)
    resposta = _call(core, "nav_existe", {"caminho": "/mapa-mental"})
    assert '"isError"' not in json.dumps(resposta)
    assert "false" in json.dumps(resposta)
    assert not (tmp_path / "mind-maps" / "PETR4.json").exists()


def test_nova_instancia_enxerga_mapa_criado_depois(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    antes = _core(tmp_path).executar("existe", {"caminho": "/mapa-mental"})
    assert antes.dados is False
    store.salvar(_mapa())
    depois = _core(tmp_path).executar("existe", {"caminho": "/mapa-mental"})
    assert depois.dados is True


def test_mcp_omite_mapa_corrompido(tmp_path: Path) -> None:
    store = JsonMindMapStore(tmp_path)
    caminho = store.caminho("RUIM")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("{", encoding="utf-8")
    store.salvar(_mapa())
    core = _core(tmp_path)
    listagem = core.executar("listar", {"caminho": "/mapa-mental"}).dados
    nomes = [item["nome"] for item in listagem["itens"]]
    assert nomes == ["PETR4"]
