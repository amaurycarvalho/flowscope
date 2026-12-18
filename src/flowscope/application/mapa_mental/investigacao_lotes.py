"""Lotes e follow-up do ciclo investigativo do mapa mental."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from flowscope.application.mapa_mental.modelos import (
    FonteColetada,
    PerguntaInvestigacao,
)
from flowscope.application.mapa_mental.recuperacao import IndiceLexical
from flowscope.application.mapa_mental.respostas import responder_lote
from flowscope.domain.llm import LLMPort
from flowscope.domain.mapa_mental import UnidadeInvestigacao, normalizar_id

MAX_FONTES_POR_LOTE = 6
MAX_CARACTERES_POR_LOTE = 18000
MAX_PERGUNTAS_POR_LOTE_RESPOSTA = 24


def _lotes_fontes(
    fontes: Sequence[FonteColetada],
    *,
    max_fontes: int = MAX_FONTES_POR_LOTE,
    max_caracteres: int = MAX_CARACTERES_POR_LOTE,
) -> Iterator[list[FonteColetada]]:
    """Agrupa fontes em lotes limitados por quantidade e caracteres."""
    lote: list[FonteColetada] = []
    caracteres = 0
    for fonte in fontes:
        tamanho = len(fonte.titulo) + len(fonte.conteudo) + 80
        if lote and (
            len(lote) >= max_fontes
            or caracteres + tamanho > max_caracteres
        ):
            yield lote
            lote, caracteres = [], 0
        lote.append(fonte)
        caracteres += tamanho
    if lote:
        yield lote


def _marca(
    inicio: int, fim: int, total: int
) -> str:
    """Formata o intervalo de fontes do lote para o progresso."""
    return f"{inicio}-{fim}/{total}" if fim > inicio else f"{inicio}/{total}"


def _perguntas_seguintes_por_fonte(
    unidades: Sequence[UnidadeInvestigacao],
    rodada: int,
    maximo_total: int,
    fontes: dict[str, FonteColetada],
) -> dict[str, list[PerguntaInvestigacao]]:
    """Retorna perguntas de follow-up apenas para as fontes que as geraram."""
    vistas: set[str] = set()
    resultado: dict[str, list[PerguntaInvestigacao]] = {}
    total = 0
    for unidade in unidades:
        if unidade.rodada != rodada - 1 or unidade.id_fonte not in fontes:
            continue
        for pergunta in unidade.novas_perguntas:
            chave = " ".join(pergunta.split()).lower()
            if not chave or chave in vistas:
                continue
            vistas.add(chave)
            total += 1
            if total > maximo_total:
                return resultado
            item = PerguntaInvestigacao(
                id=normalizar_id(f"follow-{rodada}-{total}"),
                dimensao="causal",
                pergunta=pergunta,
                motivo="follow-up",
            )
            resultado.setdefault(unidade.id_fonte, []).append(item)
    return resultado


def _responder_perguntas(
    ticker: str,
    itens: Sequence[tuple[FonteColetada, list[PerguntaInvestigacao]]],
    fontes: Sequence[FonteColetada],
    llm: LLMPort,
    *,
    rodada: int,
    indice: IndiceLexical,
) -> list[UnidadeInvestigacao]:
    """Executa o Respondedor em lotes para os itens informados."""
    resultado: list[UnidadeInvestigacao] = []
    for lote in _lotes_itens(itens):
        resultado.extend(
            responder_lote(
                ticker,
                lote,
                fontes,
                llm,
                rodada=rodada,
                indice=indice,
            )
        )
    return resultado


def _lotes_itens(
    itens: Sequence[tuple[FonteColetada, list[PerguntaInvestigacao]]],
    *,
    max_fontes: int = MAX_FONTES_POR_LOTE,
    max_caracteres: int = MAX_CARACTERES_POR_LOTE,
    max_perguntas: int = MAX_PERGUNTAS_POR_LOTE_RESPOSTA,
) -> Iterator[list[tuple[FonteColetada, list[PerguntaInvestigacao]]]]:
    """Agrupa itens fonte+perguntas em lotes limitados por tamanho e perguntas."""
    lote: list[tuple[FonteColetada, list[PerguntaInvestigacao]]] = []
    caracteres = 0
    total_perguntas = 0
    for fonte, perguntas in itens:
        tamanho = len(fonte.titulo) + len(fonte.conteudo) + 80
        if lote and (
            len(lote) >= max_fontes
            or caracteres + tamanho > max_caracteres
            or total_perguntas + len(perguntas) > max_perguntas
        ):
            yield lote
            lote, caracteres, total_perguntas = [], 0, 0
        lote.append((fonte, perguntas))
        caracteres += tamanho
        total_perguntas += len(perguntas)
    if lote:
        yield lote


