"""Testes da recuperação lexical de evidências."""

from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.recuperacao import recuperar_evidencias


def _fonte(chave: str, titulo: str, conteudo: str) -> FonteColetada:
    return FonteColetada(
        chave=chave,
        tipo="documento",
        titulo=titulo,
        caminho=f"/{chave}.pdf",
        data="2026-12-01",
        hash="h",
        conteudo=conteudo,
    )


def test_prioriza_trecho_aderente_e_respeita_limite() -> None:
    fontes = [
        _fonte("a", "Relatório", "Receita cresceu 20% em dezembro. Endividamento estável."),
        _fonte("b", "Endividamento", "A dívida líquida aumentou e elevou o risco financeiro."),
    ]
    trechos = recuperar_evidencias(
        "Qual o risco do endividamento?", fontes, maximo=1
    )
    assert len(trechos) == 1
    assert trechos[0].id_fonte == "b"
    assert "dívida" in trechos[0].trecho


def test_exclui_fonte_informada_e_ignora_pergunta_sem_tokens() -> None:
    fontes = [_fonte("a", "T", "texto sobre investimento")]
    assert recuperar_evidencias("investimento", fontes, excluir_chave="a") == []
    assert recuperar_evidencias("de a o", fontes) == []


def test_nao_usa_fontes_fora_da_colecao() -> None:
    fontes = [_fonte("a", "T", "texto sobre investimento")]
    assert recuperar_evidencias("investimento", fontes) == [
        trecho
        for trecho in recuperar_evidencias("investimento", fontes)
        if trecho.id_fonte == "a"
    ]
