"""Fase de mapas mentais ao final do lote da watchlist."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace

from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
)

logger = logging.getLogger("flowscope")


def _cancelado(ctx: object) -> bool:
    """Indica se o token do job recebeu solicitação de cancelamento."""
    token = getattr(ctx, "token", None)
    return bool(getattr(token, "is_set", False))


def _disponivel(resumo: object | None) -> bool:
    """Avalia a disponibilidade de IA do lote de mapas."""
    if resumo is None:
        return False
    provider = getattr(resumo, "disponivel", None)
    if provider is None:
        return False
    try:
        return bool(provider())
    except Exception:
        logger.warning("Falha ao verificar disponibilidade de IA", exc_info=True)
        return False


def _resultado_mapa_falha(ticker: str, exc: BaseException) -> ResultadoMapa:
    """Monta um resultado de falha isolada para o mapa de um ticker."""
    return ResultadoMapa(ticker, StatusMapa.FALHA, detalhe=str(exc))


def _progresso_do_ticker(
    indice: int,
    total: int,
    atual: int | None,
    total_interno: int | None,
) -> tuple[int, int]:
    """Retorna a posição global do lote a partir do progresso do ticker."""
    if atual is None or not total_interno:
        return indice - 1, total
    limitado = max(0, min(atual, total_interno))
    return (
        (indice - 1) * total_interno + limitado,
        total * total_interno,
    )


def _executar_mapa_ticker(
    ctx: object,
    caso_uso: object,
    ticker: str,
    indice: int,
    total: int,
) -> ResultadoMapa:
    """Atualiza o mapa de um ticker, isolando exceções inesperadas."""
    progresso = getattr(ctx, "progress", None)

    def reportar(
        detalhe: str,
        atual: int | None = None,
        total_interno: int | None = None,
    ) -> None:
        if callable(progresso):
            atual_global, total_global = _progresso_do_ticker(
                indice, total, atual, total_interno
            )
            progresso(
                detalhe=(
                    f"Atualizando mapas mentais ({indice}/{total}): "
                    f"{ticker} — {detalhe}"
                ),
                atual=atual_global,
                total=total_global,
            )

    try:
        return caso_uso.atualizar(
            ticker,
            cancel_token=getattr(ctx, "token", None),
            progress=reportar,
        )
    except Exception as exc:
        logger.warning(
            "Falha ao atualizar mapa mental de %s no lote", ticker, exc_info=True
        )
        return _resultado_mapa_falha(ticker, exc)


def _motivo_parada(mapa: ResultadoMapa) -> str:
    """Retorna o motivo de parada da fase para o desfecho de um ticker."""
    if mapa.status is StatusMapa.FALHA and "cota" in mapa.detalhe.lower():
        return "cota"
    if mapa.status is StatusMapa.CANCELADO:
        return "cancelado"
    return ""


def _percorrer_mapas(
    ctx: object,
    tickers: Sequence[str],
    caso: object,
) -> tuple[dict[str, ResultadoMapa], str]:
    """Percorre os tickers do lote retornando os desfechos e a parada."""
    mapas: dict[str, ResultadoMapa] = {}
    total = max(len(tickers), 1)
    for indice, ticker in enumerate(tickers, start=1):
        if _cancelado(ctx):
            return mapas, "cancelado"
        resultado_mapa = _executar_mapa_ticker(
            ctx, caso, ticker, indice, total
        )
        mapas[ticker] = resultado_mapa
        motivo = _motivo_parada(resultado_mapa)
        if motivo:
            return mapas, motivo
    return mapas, ""


def executar_mapas_watchlist(
    ctx: object,
    tickers: Sequence[str],
    resultado: ResultadoLoteDocumentos,
    resumo: object | None,
) -> ResultadoLoteDocumentos:
    """Executa a fase de mapas mentais ao final do lote, com IA configurada."""
    caso = getattr(resumo, "mapa", None)
    if resumo is None or caso is None or not _disponivel(resumo):
        return resultado
    if _cancelado(ctx):
        return replace(resultado, mapa_cancelado=True)
    mapas, parada = _percorrer_mapas(ctx, tickers, caso)
    return replace(
        resultado,
        mapas=mapas,
        mapa_cota_esgotada=parada == "cota",
        mapa_cancelado=_cancelado(ctx) or parada == "cancelado",
    )
