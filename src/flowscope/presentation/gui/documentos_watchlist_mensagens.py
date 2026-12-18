"""Mensagens agregadas do lote de atualização da watchlist."""

from __future__ import annotations

from typing import TYPE_CHECKING

from flowscope.presentation.gui.documentos_watchlist_mapas_msg import (
    mensagem_mapas,
)

if TYPE_CHECKING:
    from flowscope.presentation.gui.documentos_watchlist_resultado import (
        ResultadoLoteDocumentos,
    )


def _mensagem_atualizacoes(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente à atualização dos tickers."""
    if not resultado.atualizacoes:
        return None, ""
    falhas = resultado.tickers_com_falha
    texto = (
        f"Atualização: {resultado.tickers_atualizados} atualizado(s), "
        f"{resultado.tickers_sem_novidades} sem novidades, "
        f"{falhas} com falha"
    )
    return texto, "⚠" if falhas else ""


def _mensagem_noticias(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente à aquisição de notícias."""
    noticias = resultado.noticias
    if noticias is None:
        return None, ""
    if noticias.cancelado:
        return (
            f"Notícias interrompidas ({noticias.adquiridos} adquirida(s))",
            "⚠",
        )
    if noticias.falha:
        return (
            f"Notícias: {noticias.adquiridos} adquirida(s), falha(s)",
            "⚠",
        )
    if noticias.adquiridos:
        return f"Notícias: {noticias.adquiridos} adquirida(s)", ""
    return "Notícias: sem novidades", "ℹ"


def _mensagem_resumo_noticias(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente ao resumo das notícias."""
    resumo = resultado.resumo_noticias
    if resumo is None:
        return None, ""
    total = resumo.resumidos
    if resumo.cota_esgotada:
        texto_cota = (
            "Resumos de notícias interrompidos: cota da I.A. esgotada "
            f"({total} gerado(s))"
        )
        return texto_cota, "⚠"
    if resumo.cancelado:
        return (
            f"Resumos de notícias interrompidos ({total} gerado(s))",
            "⚠",
        )
    texto = (
        f"Resumos de notícias: {total} gerado(s), "
        f"{resumo.nao_conclusivos} não conclusivo(s), "
        f"{resumo.falhas} falha(s)"
    )
    return texto, "⚠" if resumo.falhas else ""


def _mensagem_resumos(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente ao resumo automático."""
    houve_resumo = bool(
        resultado.resumos
        or resultado.resumo_cota_esgotada
        or resultado.resumo_cancelado
    )
    if not houve_resumo:
        return None, ""
    total = resultado.total_resumidos
    if resultado.resumo_cota_esgotada:
        return (
            f"Resumos interrompidos: cota da I.A. esgotada ({total} gerado(s))",
            "⚠",
        )
    if resultado.resumo_cancelado:
        return f"Resumos interrompidos ({total} gerado(s))", "⚠"
    falhas = resultado.total_falhas_resumo
    texto = (
        f"Resumos: {total} gerado(s), "
        f"{resultado.total_nao_conclusivos} não conclusivo(s), "
        f"{falhas} falha(s)"
    )
    return texto, "⚠" if falhas else ""


def mensagem_lote_documentos(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str, str]:
    """Monta a mensagem agregada do desfecho do lote da watchlist."""
    partes: list[str] = []
    icone = ""
    for texto, icone_parte in (
        _mensagem_atualizacoes(resultado),
        _mensagem_noticias(resultado),
        _mensagem_resumos(resultado),
        _mensagem_resumo_noticias(resultado),
        mensagem_mapas(resultado),
    ):
        if texto:
            partes.append(texto)
            icone = icone or icone_parte
    if not partes:
        return ("Nenhuma atualização de documentos realizada.", "ℹ")
    return ("; ".join(partes) + ".", icone or "✓")
