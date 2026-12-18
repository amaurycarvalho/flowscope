"""Ciclo investigativo Questionador → Respondedor com lotes e orçamentos."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.application.mapa_mental.completions import (
    cancelado,
    chamar_com_correcao,
)
from flowscope.application.mapa_mental.investigacao_lotes import (
    _lotes_fontes,
    _marca,
    _perguntas_seguintes_por_fonte,
    _responder_perguntas,
)
from flowscope.application.mapa_mental.modelos import (
    FonteColetada,
    PerguntaInvestigacao,
)
from flowscope.application.mapa_mental.parser import parse_perguntas_lote
from flowscope.application.mapa_mental.prompts import (
    SYSTEM_PROMPT_QUESTIONADOR,
    prompt_lote,
)
from flowscope.application.mapa_mental.recuperacao import IndiceLexical
from flowscope.application.mapa_mental.respostas import lacuna
from flowscope.domain.llm import LLMPort
from flowscope.domain.mapa_mental import UnidadeInvestigacao


def _reportar(
    progress: Callable[[str], None] | None, mensagem: str
) -> None:
    """Publica progresso tolerando ausência do callback."""
    if progress is not None:
        progress(mensagem)


def _perguntar_lote(
    ticker: str,
    lote: Sequence[FonteColetada],
    llm: LLMPort,
    maximo: int,
) -> dict[str, list[PerguntaInvestigacao]] | None:
    """Retorna perguntas do Questionador para todas as fontes do lote."""
    chaves = {fonte.chave for fonte in lote}
    parser = lambda texto: parse_perguntas_lote(texto, chaves, maximo)
    resultado = chamar_com_correcao(
        llm, SYSTEM_PROMPT_QUESTIONADOR, prompt_lote(ticker, lote), parser
    )
    return resultado if isinstance(resultado, dict) else None


def _itens_do_lote(
    lote: Sequence[FonteColetada],
    perguntas_lote: dict[str, list[PerguntaInvestigacao]] | None,
) -> tuple[list[tuple[FonteColetada, list[PerguntaInvestigacao]]], list[UnidadeInvestigacao]]:
    """Separa fontes com perguntas válidas das que geraram lacuna."""
    if perguntas_lote is None:
        return [], [
            lacuna(fonte, 1, "Perguntas inválidas") for fonte in lote
        ]
    itens: list[tuple[FonteColetada, list[PerguntaInvestigacao]]] = []
    lacunas: list[UnidadeInvestigacao] = []
    for fonte in lote:
        perguntas = perguntas_lote.get(fonte.chave)
        if perguntas:
            itens.append((fonte, perguntas))
        else:
            lacunas.append(lacuna(fonte, 1, "Perguntas inválidas"))
    return itens, lacunas


def _rodada_inicial(
    ticker: str,
    fontes: Sequence[FonteColetada],
    pendentes: Sequence[FonteColetada],
    llm: LLMPort,
    indice: IndiceLexical,
    *,
    max_perguntas: int,
    cancel_token: object | None,
    progress: Callable[[str], None] | None,
) -> list[UnidadeInvestigacao]:
    """Executa a primeira rodada em lotes de fontes."""
    unidades: list[UnidadeInvestigacao] = []
    total = len(pendentes)
    processadas = 0
    for lote in _lotes_fontes(pendentes):
        if cancelado(cancel_token):
            raise OperacaoCancelada()
        inicio = processadas + 1
        processadas += len(lote)
        marca = _marca(inicio, processadas, total)
        _reportar(progress, f"Investigando fontes ({marca})")
        _reportar(progress, f"Formulando perguntas ({marca})")
        perguntas_lote = _perguntar_lote(ticker, lote, llm, max_perguntas)
        itens, lacunas = _itens_do_lote(lote, perguntas_lote)
        unidades.extend(lacunas)
        if itens:
            _reportar(progress, f"Respondendo perguntas ({marca})")
            unidades.extend(
                _responder_perguntas(
                    ticker, itens, fontes, llm, rodada=1, indice=indice
                )
            )
    return unidades


def _rodada_followup(
    ticker: str,
    fontes: Sequence[FonteColetada],
    unidades: list[UnidadeInvestigacao],
    llm: LLMPort,
    indice: IndiceLexical,
    rodada: int,
    max_extras: int,
    cancel_token: object | None,
    progress: Callable[[str], None] | None,
) -> list[UnidadeInvestigacao]:
    """Executa follow-up apenas para fontes que geraram novas perguntas."""
    por_fonte = _perguntas_seguintes_por_fonte(
        unidades, rodada, max_extras, {f.chave: f for f in fontes}
    )
    if not por_fonte:
        return []
    fontes_por_chave = {f.chave: f for f in fontes}
    itens = [
        (fontes_por_chave[chave], por_fonte[chave])
        for chave in sorted(por_fonte)
    ]
    _reportar(progress, f"Investigando follow-up (rodada {rodada})")
    return _responder_perguntas(
        ticker, itens, fontes, llm, rodada=rodada, indice=indice
    )


def investigar(
    ticker: str,
    fontes: Sequence[FonteColetada],
    pendentes: Sequence[FonteColetada],
    llm: LLMPort,
    *,
    max_perguntas: int,
    max_rodadas: int,
    max_extras: int,
    cancel_token: object | None,
    progress: Callable[[str], None] | None,
) -> list[UnidadeInvestigacao]:
    """Executa o ciclo investigativo em lotes com orçamentos de rodadas."""
    indice = IndiceLexical(fontes)
    unidades = _rodada_inicial(
        ticker,
        fontes,
        pendentes,
        llm,
        indice,
        max_perguntas=max_perguntas,
        cancel_token=cancel_token,
        progress=progress,
    )
    for rodada in range(2, max_rodadas + 1):
        if cancelado(cancel_token):
            raise OperacaoCancelada()
        extras = _rodada_followup(
            ticker,
            fontes,
            unidades,
            llm,
            indice,
            rodada,
            max_extras,
            cancel_token,
            progress,
        )
        if not extras:
            break
        unidades.extend(extras)
    return unidades
