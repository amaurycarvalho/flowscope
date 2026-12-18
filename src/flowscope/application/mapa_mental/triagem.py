"""Triagem cacheada de relevância das notícias para um ticker."""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence

from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.parser import parse_triagem
from flowscope.application.mapa_mental.progresso import (
    ProgressoCallback,
    escalonar,
    notificar,
)
from flowscope.application.mapa_mental.prompts import (
    PROMPT_CORRECAO_JSON,
    SYSTEM_PROMPT_TRIAGEM,
)
from flowscope.domain.llm import LLMPort
from flowscope.domain.mapa_mental import TriagemNoticia

logger = logging.getLogger("flowscope")


def _prompt_noticia(ticker: str, fonte: FonteColetada) -> str:
    """Monta a mensagem de triagem de uma notícia candidata."""
    return (
        f"Ticker: {ticker}\n"
        f"Título: {fonte.titulo}\n"
        f"Data: {fonte.data}\n"
        f"URL: {fonte.caminho}\n\n"
        f"Conteúdo:\n{fonte.conteudo}"
    )


def _triar_com_llm(
    ticker: str,
    fonte: FonteColetada,
    llm: LLMPort,
) -> tuple[bool, str] | None:
    """Consulta a LLM e faz uma tentativa extra de correção de JSON."""
    mensagens = [{"role": "user", "content": _prompt_noticia(ticker, fonte)}]
    for tentativa in range(2):
        try:
            resposta = llm.complete(
                mensagens, system_prompt=SYSTEM_PROMPT_TRIAGEM
            )
        except Exception:
            logger.warning(
                "Falha na triagem de notícia para %s: %s",
                ticker,
                fonte.chave,
                exc_info=True,
            )
            return None
        resultado = parse_triagem(resposta.texto)
        if resultado is not None:
            return resultado
        if tentativa == 0:
            mensagens.append({"role": "assistant", "content": resposta.texto})
            mensagens.append({"role": "user", "content": PROMPT_CORRECAO_JSON})
    return None


def _triagem_existente(
    cache: Mapping[str, TriagemNoticia], hash_noticia: str
) -> TriagemNoticia | None:
    """Retorna a triagem cacheada do hash, quando existir."""
    return cache.get(hash_noticia)


def triar_noticias(
    ticker: str,
    candidatas: Sequence[FonteColetada],
    cache: Mapping[str, TriagemNoticia],
    llm: LLMPort | None,
    *,
    prompt_version: str,
    modelo: str,
    agora: str,
    progress: ProgressoCallback | None = None,
) -> tuple[list[FonteColetada], tuple[TriagemNoticia, ...]]:
    """Seleciona notícias relevantes reutilizando triagens por hash."""
    selecionadas: list[FonteColetada] = []
    atualizadas: dict[str, TriagemNoticia] = dict(cache)
    total = len(candidatas)
    for indice, fonte in enumerate(candidatas, start=1):
        notificar(
            progress,
            f"Triagem de notícias ({indice}/{total})",
            escalonar(indice - 1, total, 5, 15),
            100,
        )
        existente = _triagem_existente(cache, fonte.hash)
        if existente is not None:
            if existente.relevante:
                selecionadas.append(fonte)
            continue
        if llm is None:
            continue
        decisao = _triar_com_llm(ticker, fonte, llm)
        if decisao is None:
            continue
        relevante, motivo = decisao
        atualizadas[fonte.hash] = TriagemNoticia(
            hash_noticia=fonte.hash,
            relevante=relevante,
            motivo=motivo,
            triado_em=agora,
            prompt_version=prompt_version,
            modelo=modelo,
        )
        if relevante:
            selecionadas.append(fonte)
    return selecionadas, tuple(atualizadas.values())
