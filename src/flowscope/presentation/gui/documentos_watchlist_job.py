"""Trabalho em background da atualização de documentos de toda a watchlist.

Percorre os tickers na ordem recebida reutilizando os executores por ticker e,
ao final, executa o resumo automático dos documentos pendentes quando a IA está
configurada. Publica progresso e respeita o cancelamento cooperativo.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from flowscope.application.documentos.lote_execucao import (
    ResultadoResumos,
    executar_resumos,
)
from flowscope.domain.llm import LLMRateLimitError
from flowscope.presentation.documentos_lote import PendenciasDocumentos
from flowscope.presentation.gui.background.job import Politica
from flowscope.presentation.gui.documentos_job import (
    ResultadoAtualizacao,
    executar_atualizacao,
    executar_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_mapas import (
    executar_mapas_watchlist,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    ResultadoResumoTicker,
)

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


class _ContextoProgressoWatchlist:
    """Contexto que prefixa ticker, fase e contagem ao progresso do lote."""

    def __init__(
        self: _ContextoProgressoWatchlist,
        ctx: object,
        prefixo: str,
        indice: int,
        total_tickers: int,
        ticker: str,
    ) -> None:
        self._ctx = ctx
        self._prefixo = prefixo
        self._indice = indice
        self._total_tickers = max(total_tickers, 1)
        self._ticker = ticker

    @property
    def token(self: _ContextoProgressoWatchlist) -> object:
        """Retorna o token de cancelamento do job."""
        return self._ctx.token

    def raise_if_cancelled(self: _ContextoProgressoWatchlist) -> None:
        """Repassa a verificação de cancelamento ao contexto do job."""
        self._ctx.raise_if_cancelled()

    def progress(
        self: _ContextoProgressoWatchlist,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        """Publica o progresso com ticker, fase e contagem interna."""
        label = (
            f"{self._prefixo} ({self._indice}/{self._total_tickers}): "
            f"{self._ticker}"
        )
        if detalhe:
            label = f"{label} — {detalhe}"
        if atual is not None and total:
            label = f"{label} ({atual}/{total})"
        self._ctx.progress(
            detalhe=label,
            atual=self._indice - 1,
            total=self._total_tickers,
            dados=dados,
        )

    def __getattr__(self: _ContextoProgressoWatchlist, nome: str) -> object:
        return getattr(self._ctx, nome)


class _ContextoResumoWatchlist(_ContextoProgressoWatchlist):
    """Contexto do lote de resumo que contabiliza erros, cota e resultados."""

    def __init__(
        self: _ContextoResumoWatchlist,
        ctx: object,
        prefixo: str,
        indice: int,
        total_tickers: int,
        ticker: str,
    ) -> None:
        super().__init__(ctx, prefixo, indice, total_tickers, ticker)
        self.erros: list[BaseException] = []
        self.resumidos = 0
        self.cota_esgotada = False

    def erro(
        self: _ContextoResumoWatchlist,
        excecao: BaseException,
        dados: object = None,
    ) -> None:
        """Registra falha por item e sinaliza esgotamento de cota."""
        self.erros.append(excecao)
        if isinstance(excecao, LLMRateLimitError):
            self.cota_esgotada = True

    def resultado(
        self: _ContextoResumoWatchlist,
        valor: object = None,
        dados: object = None,
    ) -> None:
        """Contabiliza resumos efetivamente gerados no lote."""
        if isinstance(valor, tuple) and valor and valor[0] is not None:
            self.resumidos += 1


def _cancelado(ctx: object) -> bool:
    """Indica se o token do job recebeu solicitação de cancelamento."""
    token = getattr(ctx, "token", None)
    return bool(getattr(token, "is_set", False))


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


def _executar_resumos_watchlist(
    ctx: object,
    tickers: Sequence[str],
    atualizacoes: dict[str, ResultadoAtualizacao],
    resumo: RecursosResumoWatchlist | None,
) -> ResultadoLoteDocumentos:
    """Executa a fase de resumo automático após a atualização em lote."""
    if not _resumo_disponivel(resumo):
        return ResultadoLoteDocumentos(atualizacoes=atualizacoes)
    if _cancelado(ctx):
        return ResultadoLoteDocumentos(
            atualizacoes=atualizacoes, resumo_cancelado=True
        )
    alvos = _detectar_alvos_resumo(ctx, tickers, resumo)
    if _cancelado(ctx):
        return ResultadoLoteDocumentos(
            atualizacoes=atualizacoes, resumo_cancelado=True
        )
    if not alvos:
        return ResultadoLoteDocumentos(atualizacoes=atualizacoes)
    resumos, cota = _executar_alvos_resumo(ctx, resumo, alvos)
    return ResultadoLoteDocumentos(
        atualizacoes=atualizacoes,
        resumos=resumos,
        resumo_cota_esgotada=cota,
        resumo_cancelado=_cancelado(ctx)
        or any(item.cancelado for item in resumos.values()),
    )


def executar_atualizacao_watchlist(
    ctx: object,
    tickers: Sequence[str],
    reference_date: date,
    *,
    aquisicao_documentos: object,
    aquisicao_titulos: object | None = None,
    deduplicar: Callable[[str, object], None] | None = None,
    resumo: RecursosResumoWatchlist | None = None,
) -> ResultadoLoteDocumentos:
    """Atualiza os documentos de todos os tickers e resume pendentes ao final."""
    alvos = list(tickers)
    if not alvos:
        return ResultadoLoteDocumentos()
    atualizacoes = _executar_atualizacoes(
        ctx,
        alvos,
        reference_date,
        aquisicao_documentos,
        aquisicao_titulos,
        deduplicar,
    )
    resultado = _executar_resumos_watchlist(ctx, alvos, atualizacoes, resumo)
    return executar_mapas_watchlist(ctx, alvos, resultado, resumo)
