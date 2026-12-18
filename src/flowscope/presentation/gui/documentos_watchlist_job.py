"""Trabalho em background da atualização de documentos de toda a watchlist.

Percorre os tickers na ordem recebida reutilizando os executores por ticker e,
ao final, executa o resumo automático dos documentos pendentes quando a IA está
configurada. Publica progresso e respeita o cancelamento cooperativo.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date

from flowscope.application.documentos.lote_execucao import (
    ResultadoResumos,
    executar_resumos,
)
from flowscope.presentation.documentos_lote import PendenciasDocumentos
from flowscope.presentation.gui.background.job import Politica
from flowscope.presentation.gui.documentos_job import (
    ResultadoAtualizacao,
    executar_atualizacao,
    executar_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_contexto import (
    _cancelado,
    _ContextoProgressoWatchlist,
    _ContextoResumoWatchlist,
)
from flowscope.presentation.gui.documentos_watchlist_mapas import (
    executar_mapas_watchlist,
)
from flowscope.presentation.gui.documentos_watchlist_noticias import (
    _executar_noticias_watchlist,
    _executar_resumo_noticias_watchlist,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    ResultadoResumoTicker,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    SelecaoAtualizarTudo,
)
from flowscope.presentation.gui.noticias_job import executar_noticias
from flowscope.presentation.noticias_lote import RecursosNoticiasWatchlist

logger = logging.getLogger("flowscope")

#: Grupo de exclusão e política do lote de documentos da watchlist.
GRUPO = "documentos-watchlist"
POLITICA = Politica.LATEST_WINS


def lote_ativo(background: object | None) -> bool:
    """Indica se o lote de documentos da watchlist está ativo no gerenciador."""
    if background is None:
        return False
    tem_ativo = getattr(background, "tem_ativo", None)
    return bool(tem_ativo(GRUPO)) if callable(tem_ativo) else False


@dataclass(frozen=True)
class RecursosResumoWatchlist:
    """Serviços necessários à fase de resumo automático do lote."""

    disponivel: Callable[[], bool]
    detectar_pendencias: Callable[[str], PendenciasDocumentos]
    painel: object
    inferencia: object | None = None
    mapa: object | None = None


def _resumo_disponivel(resumo: RecursosResumoWatchlist | None) -> bool:
    """Avalia a disponibilidade de IA tolerando configuração ilegível."""
    if resumo is None:
        return False
    try:
        return bool(resumo.disponivel())
    except Exception:
        logger.warning("Falha ao verificar disponibilidade de IA", exc_info=True)
        return False


def _atualizar_ticker(
    ctx: object,
    ticker: str,
    reference_date: date,
    indice: int,
    total_tickers: int,
    aquisicao_documentos: object,
    aquisicao_titulos: object | None,
    deduplicar: Callable[[str, object], None] | None,
) -> ResultadoAtualizacao:
    """Executa a atualização de um ticker reutilizando o fluxo por ticker."""
    progresso = _ContextoProgressoWatchlist(
        ctx, "Atualizando documentos", indice, total_tickers, ticker
    )
    descrever = getattr(progresso, "descrever", None)
    if callable(descrever):
        descrever(f"Atualizando documentos de {ticker}")
    if aquisicao_titulos is None:
        documentos = executar_documentos(
            progresso,
            aquisicao_documentos,
            ticker,
            reference_date,
            deduplicar,
        )
        return ResultadoAtualizacao(documentos=documentos)
    return executar_atualizacao(
        progresso,
        aquisicao_documentos,
        aquisicao_titulos,
        ticker,
        reference_date,
        deduplicar,
    )


def _executar_atualizacoes(
    ctx: object,
    tickers: Sequence[str],
    reference_date: date,
    aquisicao_documentos: object,
    aquisicao_titulos: object | None,
    deduplicar: Callable[[str, object], None] | None,
) -> dict[str, ResultadoAtualizacao]:
    """Atualiza todos os tickers em ordem, isolando falhas por ticker."""
    atualizacoes: dict[str, ResultadoAtualizacao] = {}
    total = len(tickers)
    for indice, ticker in enumerate(tickers, start=1):
        if _cancelado(ctx):
            break
        ctx.progress(
            detalhe=(
                f"Atualizando documentos ({indice}/{total}): "
                f"{ticker} — consultando fontes…"
            ),
            atual=indice - 1,
            total=max(total, 1),
        )
        resultado = _atualizar_ticker(
            ctx,
            ticker,
            reference_date,
            indice,
            total,
            aquisicao_documentos,
            aquisicao_titulos,
            deduplicar,
        )
        atualizacoes[ticker] = resultado
        ctx.progress(
            detalhe=f"Atualizando documentos ({indice}/{total}): {ticker}",
            atual=indice,
            total=max(total, 1),
        )
        if _cancelado(ctx):
            break
    return atualizacoes


def _detectar_alvos_resumo(
    ctx: object,
    tickers: Sequence[str],
    resumo: RecursosResumoWatchlist,
) -> list[tuple[str, tuple]]:
    """Resolve, em background, os tickers com pendências de resumo."""
    alvos: list[tuple[str, tuple]] = []
    for ticker in tickers:
        if _cancelado(ctx):
            break
        try:
            pendencias = resumo.detectar_pendencias(ticker)
        except Exception:
            logger.warning(
                "Falha ao detectar pendências de %s", ticker, exc_info=True
            )
            continue
        if pendencias is not None and not pendencias.vazia:
            alvos.append((ticker, tuple(pendencias.documentos)))
    return alvos


def _resultado_resumo_ticker(
    ctx: object,
    ticker: str,
    progresso: _ContextoResumoWatchlist,
    resultado: ResultadoResumos,
) -> ResultadoResumoTicker:
    """Monta o desfecho do resumo de um ticker com falhas e cancelamento."""
    inferencia = getattr(resultado, "inferencia", None)
    falhas = len(progresso.erros) + int(getattr(inferencia, "falhas", 0) or 0)
    return ResultadoResumoTicker(
        ticker=ticker,
        resultado=resultado,
        resumidos=progresso.resumidos,
        falhas=falhas,
        cota_esgotada=progresso.cota_esgotada,
        cancelado=_cancelado(ctx) or bool(getattr(inferencia, "cancelada", False)),
    )


def _processar_resumo_ticker(
    ctx: object,
    resumo: RecursosResumoWatchlist,
    ticker: str,
    documentos: tuple,
    indice: int,
    total_tickers: int,
) -> ResultadoResumoTicker:
    """Executa o lote de resumo de um ticker sem diálogo de finalização."""
    progresso = _ContextoResumoWatchlist(
        ctx, "Resumindo pendentes", indice, total_tickers, ticker
    )
    try:
        resultado = executar_resumos(
            progresso,
            resumo.painel,
            list(documentos),
            inferencia=resumo.inferencia,
            ticker=ticker,
        )
    except Exception:
        logger.warning(
            "Falha no resumo automático de %s", ticker, exc_info=True
        )
        resultado = ResultadoResumos()
        progresso.erros.append(RuntimeError("falha no resumo"))
    return _resultado_resumo_ticker(ctx, ticker, progresso, resultado)


def _executar_alvos_resumo(
    ctx: object,
    resumo: RecursosResumoWatchlist,
    alvos: list[tuple[str, tuple]],
) -> tuple[dict[str, ResultadoResumoTicker], bool]:
    """Processa os tickers pendentes até concluir, faltar cota ou cancelar."""
    resumos: dict[str, ResultadoResumoTicker] = {}
    cota = False
    total = len(alvos)
    for indice, (ticker, documentos) in enumerate(alvos, start=1):
        if _cancelado(ctx):
            break
        desfecho = _processar_resumo_ticker(
            ctx, resumo, ticker, documentos, indice, total
        )
        resumos[ticker] = desfecho
        ctx.progress(
            detalhe=f"Resumindo pendentes ({indice}/{total}): {ticker}",
            atual=indice,
            total=max(total, 1),
        )
        if desfecho.cota_esgotada:
            cota = True
            break
    return resumos, cota


def _resumos_documentos_watchlist(
    ctx: object,
    tickers: Sequence[str],
    resumo: RecursosResumoWatchlist | None,
) -> ResultadoLoteDocumentos:
    """Executa apenas a fase de resumo de documentos do lote."""
    if not _resumo_disponivel(resumo):
        return ResultadoLoteDocumentos()
    if _cancelado(ctx):
        return ResultadoLoteDocumentos(resumo_cancelado=True)
    ctx.progress(
        detalhe="Resumindo pendentes: detectando pendências…",
        atual=0,
        total=max(len(tickers), 1),
    )
    alvos = _detectar_alvos_resumo(ctx, tickers, resumo)
    if _cancelado(ctx):
        return ResultadoLoteDocumentos(resumo_cancelado=True)
    if not alvos:
        return ResultadoLoteDocumentos()
    resumos, cota = _executar_alvos_resumo(ctx, resumo, alvos)
    return ResultadoLoteDocumentos(
        resumos=resumos,
        resumo_cota_esgotada=cota,
        resumo_cancelado=_cancelado(ctx)
        or any(item.cancelado for item in resumos.values()),
    )


def _aplicar_resumos_watchlist(
    ctx: object,
    tickers: Sequence[str],
    resultado: ResultadoLoteDocumentos,
    resumo: RecursosResumoWatchlist | None,
    noticias: RecursosNoticiasWatchlist | None,
) -> ResultadoLoteDocumentos:
    """Executa resumos de documentos e, em seguida, resumos de notícias."""
    docs = _resumos_documentos_watchlist(ctx, tickers, resumo)
    resultado = replace(
        resultado,
        resumos=docs.resumos,
        resumo_cota_esgotada=docs.resumo_cota_esgotada,
        resumo_cancelado=docs.resumo_cancelado,
    )
    if _cancelado(ctx) or docs.resumo_cota_esgotada:
        return resultado
    resumo_noticias = _executar_resumo_noticias_watchlist(
        ctx, noticias, executar_resumos
    )
    if resumo_noticias is None:
        return resultado
    return replace(resultado, resumo_noticias=resumo_noticias)


def _etapa_documentos(
    ctx: object,
    escolha: SelecaoAtualizarTudo,
    resultado: ResultadoLoteDocumentos,
    alvos: Sequence[str],
    reference_date: date,
    aquisicao_documentos: object,
    aquisicao_titulos: object | None,
    deduplicar: Callable[[str, object], None] | None,
) -> ResultadoLoteDocumentos:
    """Executa a etapa de documentos somente se selecionada e não cancelada."""
    if not escolha.documentos or _cancelado(ctx):
        return resultado
    atualizacoes = _executar_atualizacoes(
        ctx,
        alvos,
        reference_date,
        aquisicao_documentos,
        aquisicao_titulos,
        deduplicar,
    )
    return replace(resultado, atualizacoes=atualizacoes)


def _etapa_noticias(
    ctx: object,
    escolha: SelecaoAtualizarTudo,
    resultado: ResultadoLoteDocumentos,
    reference_date: date,
    aquisicao_noticias: object | None,
    deduplicar_noticias: Callable[[object], None] | None,
) -> ResultadoLoteDocumentos:
    """Executa a etapa de notícias somente se selecionada e não cancelada."""
    if not escolha.noticias or _cancelado(ctx):
        return resultado
    noticias = _executar_noticias_watchlist(
        ctx,
        reference_date,
        aquisicao_noticias,
        deduplicar_noticias,
        executar_noticias,
    )
    return replace(resultado, noticias=noticias)


def _etapa_resumos(
    ctx: object,
    escolha: SelecaoAtualizarTudo,
    resultado: ResultadoLoteDocumentos,
    alvos: Sequence[str],
    resumo: RecursosResumoWatchlist | None,
    noticias: RecursosNoticiasWatchlist | None,
) -> ResultadoLoteDocumentos:
    """Executa a etapa de resumos somente se selecionada e não cancelada."""
    if not escolha.resumos or _cancelado(ctx):
        return resultado
    return _aplicar_resumos_watchlist(
        ctx, alvos, resultado, resumo, noticias
    )


def _etapa_mapas(
    ctx: object,
    escolha: SelecaoAtualizarTudo,
    resultado: ResultadoLoteDocumentos,
    alvos: Sequence[str],
    resumo: RecursosResumoWatchlist | None,
) -> ResultadoLoteDocumentos:
    """Executa a etapa de mapas somente se selecionada e não cancelada."""
    if not escolha.mapas_mentais or _cancelado(ctx):
        return resultado
    return executar_mapas_watchlist(ctx, alvos, resultado, resumo)


def executar_atualizacao_watchlist(
    ctx: object,
    tickers: Sequence[str],
    reference_date: date,
    *,
    aquisicao_documentos: object,
    aquisicao_titulos: object | None = None,
    deduplicar: Callable[[str, object], None] | None = None,
    resumo: RecursosResumoWatchlist | None = None,
    selecao: SelecaoAtualizarTudo | None = None,
    aquisicao_noticias: object | None = None,
    deduplicar_noticias: Callable[[object], None] | None = None,
    noticias: RecursosNoticiasWatchlist | None = None,
) -> ResultadoLoteDocumentos:
    """Executa somente as etapas selecionadas de "Atualizar tudo", em ordem."""
    alvos = list(tickers)
    if not alvos:
        return ResultadoLoteDocumentos()
    escolha = selecao if selecao is not None else SelecaoAtualizarTudo()
    resultado = ResultadoLoteDocumentos()
    resultado = _etapa_documentos(
        ctx,
        escolha,
        resultado,
        alvos,
        reference_date,
        aquisicao_documentos,
        aquisicao_titulos,
        deduplicar,
    )
    resultado = _etapa_noticias(
        ctx,
        escolha,
        resultado,
        reference_date,
        aquisicao_noticias,
        deduplicar_noticias,
    )
    resultado = _etapa_resumos(
        ctx, escolha, resultado, alvos, resumo, noticias
    )
    return _etapa_mapas(ctx, escolha, resultado, alvos, resumo)
