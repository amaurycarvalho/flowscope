"""Etapas de notícias e resumo de notícias do lote "Atualizar tudo"."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date

from flowscope.application.documentos.lote_execucao import (
    ResultadoResumos,
    executar_resumos,
)
from flowscope.presentation.gui.documentos_watchlist_contexto import (
    _cancelado,
    _ContextoResumoWatchlist,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoNoticiasWatchlist,
    ResultadoResumoNoticias,
)
from flowscope.presentation.gui.noticias_job import executar_noticias
from flowscope.presentation.noticias_lote import RecursosNoticiasWatchlist

logger = logging.getLogger("flowscope")


class _ContextoNoticiasWatchlist:
    """Contexto da aquisição de notícias que prefixa a etapa e registra falhas."""

    def __init__(
        self: _ContextoNoticiasWatchlist,
        ctx: object,
        prefixo: str = "Atualizando notícias",
    ) -> None:
        self._ctx = ctx
        self._prefixo = prefixo
        self.falha = False

    @property
    def token(self: _ContextoNoticiasWatchlist) -> object:
        """Retorna o token de cancelamento do job."""
        return self._ctx.token

    def raise_if_cancelled(self: _ContextoNoticiasWatchlist) -> None:
        """Repassa a verificação de cancelamento ao contexto do job."""
        self._ctx.raise_if_cancelled()

    def progress(
        self: _ContextoNoticiasWatchlist,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        """Publica o progresso prefixado com o nome da etapa de notícias."""
        label = f"{self._prefixo} — {detalhe}" if detalhe else self._prefixo
        self._ctx.progress(
            detalhe=label, atual=atual, total=total, dados=dados
        )

    def erro(
        self: _ContextoNoticiasWatchlist,
        excecao: BaseException,
        dados: object = None,
    ) -> None:
        """Registra a falha da aquisição ou do housekeeping de notícias."""
        self.falha = True

    def __getattr__(self: _ContextoNoticiasWatchlist, nome: str) -> object:
        return getattr(self._ctx, nome)


def _resumo_noticias_disponivel(
    noticias: RecursosNoticiasWatchlist | None,
) -> bool:
    """Avalia a disponibilidade de IA para o resumo de notícias."""
    if noticias is None:
        return False
    try:
        return bool(noticias.disponivel())
    except Exception:
        logger.warning(
            "Falha ao verificar disponibilidade de IA para notícias",
            exc_info=True,
        )
        return False


def _detectar_pendencias_noticias(
    noticias: RecursosNoticiasWatchlist,
) -> list:
    """Obtém as notícias pendentes a partir do cache, na ordem aplicada."""
    detector = getattr(noticias, "detectar_pendencias", None)
    if callable(detector):
        return list(detector() or [])
    painel = getattr(noticias, "painel", None)
    metodo = getattr(painel, "pendentes_ordenados", None)
    if callable(metodo):
        return list(metodo() or [])
    return []


def _executar_resumo_noticias_watchlist(
    ctx: object,
    noticias: RecursosNoticiasWatchlist | None,
    executor_resumos: Callable[..., ResultadoResumos] | None = None,
) -> ResultadoResumoNoticias | None:
    """Resume em lote as notícias pendentes, sem diálogo de finalização."""
    if not _resumo_noticias_disponivel(noticias):
        return None
    if _cancelado(ctx):
        return ResultadoResumoNoticias(cancelado=True)
    progresso = _ContextoResumoWatchlist(ctx, "Resumindo notícias", 1, 1, "")
    progresso.progress(detalhe="detectando pendências…", atual=0, total=1)
    try:
        pendentes = _detectar_pendencias_noticias(noticias)
    except Exception:
        logger.warning(
            "Falha ao detectar pendências de notícias", exc_info=True
        )
        return ResultadoResumoNoticias(falhas=1)
    if _cancelado(ctx):
        return ResultadoResumoNoticias(cancelado=True)
    if not pendentes:
        return None
    executar = executor_resumos or executar_resumos
    try:
        resultado = executar(
            progresso,
            noticias.painel,
            pendentes,
            continuar_em_erro=True,
        )
    except Exception:
        logger.warning(
            "Falha no resumo automático de notícias", exc_info=True
        )
        resultado = ResultadoResumos()
        progresso.erros.append(RuntimeError("falha no resumo de notícias"))
    return ResultadoResumoNoticias(
        resultado=resultado,
        resumidos=progresso.resumidos,
        falhas=len(progresso.erros),
        cota_esgotada=progresso.cota_esgotada,
        cancelado=_cancelado(ctx),
    )


def _executar_noticias_watchlist(
    ctx: object,
    reference_date: date,
    aquisicao: object | None,
    deduplicar: Callable[[object], None] | None,
    executor_noticias: Callable[..., int] | None = None,
) -> ResultadoNoticiasWatchlist:
    """Executa a aquisição e a deduplicação de notícias, isolando falhas."""
    if aquisicao is None:
        return ResultadoNoticiasWatchlist()
    progresso = _ContextoNoticiasWatchlist(ctx)
    progresso.progress(detalhe="consultando fontes…", atual=0, total=1)
    descrever = getattr(progresso, "descrever", None)
    if callable(descrever):
        descrever("Atualizando notícias")
    executar = executor_noticias or executar_noticias
    try:
        adquiridos = executar(
            progresso, aquisicao, reference_date, deduplicar
        )
    except Exception:
        logger.warning(
            "Falha na etapa de notícias do lote da watchlist", exc_info=True
        )
        progresso.falha = True
        adquiridos = 0
    return ResultadoNoticiasWatchlist(
        adquiridos=adquiridos or 0,
        falha=progresso.falha,
        cancelado=_cancelado(ctx),
    )
