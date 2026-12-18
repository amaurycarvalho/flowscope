"""Parsers em lote das respostas dos analistas para várias fontes."""

from __future__ import annotations

from collections.abc import Mapping

from flowscope.application.mapa_mental.modelos import (
    PerguntaInvestigacao,
    RespostaInvestigacao,
)
from flowscope.application.mapa_mental.parser_base import _lista, _texto, extrair_json
from flowscope.application.mapa_mental.parser_investigacao import (
    _pergunta_de_item,
    _resposta_convertida,
)


def _perguntas_de_fonte(
    itens: object,
    chave: str,
    maximo: int,
    vistos: set[str] | None = None,
) -> list[PerguntaInvestigacao]:
    """Retorna perguntas normalizadas de uma fonte da resposta em lote."""
    vistos = vistos if vistos is not None else set()
    perguntas: list[PerguntaInvestigacao] = []
    for indice, item in enumerate(_lista(itens)[:maximo], start=1):
        pergunta = _pergunta_de_item(item, indice, vistos)
        if pergunta is not None:
            perguntas.append(pergunta)
    return perguntas


def parse_perguntas_lote(
    texto: str, chaves: set[str], maximo: int
) -> dict[str, list[PerguntaInvestigacao]] | None:
    """Retorna perguntas por chave de fonte a partir da resposta do Questionador."""
    dados = extrair_json(texto)
    if not isinstance(dados, dict):
        return None
    if isinstance(dados.get("fontes"), list):
        return _perguntas_por_chave(dados["fontes"], chaves, maximo)
    if isinstance(dados.get("perguntas"), list) and len(chaves) == 1:
        chave = next(iter(chaves))
        itens = _perguntas_de_fonte(dados["perguntas"], chave, maximo)
        if itens:
            return {chave: itens}
    return None


def _perguntas_por_chave(
    itens: object, chaves: set[str], maximo: int
) -> dict[str, list[PerguntaInvestigacao]] | None:
    """Agrupa perguntas por id_fonte, ignorando fontes fora do lote."""
    resultado: dict[str, list[PerguntaInvestigacao]] = {}
    for item in _lista(itens):
        if not isinstance(item, dict):
            continue
        chave = _texto(item.get("id_fonte"))
        if chave not in chaves or chave in resultado:
            continue
        perguntas = _perguntas_de_fonte(
            item.get("perguntas"), chave, maximo, set()
        )
        if perguntas:
            resultado[chave] = perguntas
    return resultado or None


def parse_respostas_lote(
    texto: str,
    perguntas_por_fonte: Mapping[str, list[PerguntaInvestigacao]],
    *,
    fontes_validas: set[str] | None,
    rodada: int = 1,
    maximo_novas_por_resposta: int = 4,
) -> dict[str, list[RespostaInvestigacao]] | None:
    """Retorna respostas por chave de fonte a partir da resposta do Respondedor."""
    dados = extrair_json(texto)
    if not isinstance(dados, dict):
        return None
    if isinstance(dados.get("fontes"), list):
        return _respostas_por_chave(
            dados["fontes"],
            perguntas_por_fonte,
            fontes_validas=fontes_validas,
            maximo_novas=maximo_novas_por_resposta,
        )
    if isinstance(dados.get("respostas"), list) and len(perguntas_por_fonte) == 1:
        chave = next(iter(perguntas_por_fonte))
        respostas = _respostas_de_fonte(
            dados["respostas"],
            perguntas_por_fonte[chave],
            chave,
            fontes_validas=fontes_validas,
            maximo_novas=maximo_novas_por_resposta,
        )
        if respostas:
            return {chave: respostas}
    return None


def _respostas_por_chave(
    itens: object,
    perguntas_por_fonte: Mapping[str, list[PerguntaInvestigacao]],
    *,
    fontes_validas: set[str] | None,
    maximo_novas: int,
) -> dict[str, list[RespostaInvestigacao]] | None:
    """Agrupa respostas por id_fonte, ignorando fontes fora do lote."""
    resultado: dict[str, list[RespostaInvestigacao]] = {}
    for item in _lista(itens):
        if not isinstance(item, dict):
            continue
        chave = _texto(item.get("id_fonte"))
        if chave not in perguntas_por_fonte or chave in resultado:
            continue
        respostas = _respostas_de_fonte(
            item.get("respostas"),
            perguntas_por_fonte[chave],
            chave,
            fontes_validas=fontes_validas,
            maximo_novas=maximo_novas,
        )
        if respostas:
            resultado[chave] = respostas
    return resultado or None


def _respostas_de_fonte(
    itens: object,
    perguntas: list[PerguntaInvestigacao],
    id_fonte: str,
    *,
    fontes_validas: set[str] | None,
    maximo_novas: int,
) -> list[RespostaInvestigacao]:
    """Retorna respostas de uma fonte usando o mapa de perguntas dela."""
    por_id = {p.id: p for p in perguntas}
    por_texto = {p.pergunta: p for p in perguntas}
    resultado: list[RespostaInvestigacao] = []
    for item in _lista(itens):
        resposta = _resposta_convertida(
            item,
            por_id,
            por_texto,
            id_fonte=id_fonte,
            fontes_validas=fontes_validas,
            maximo_novas=maximo_novas,
        )
        if resposta is not None:
            resultado.append(resposta)
    return resultado
