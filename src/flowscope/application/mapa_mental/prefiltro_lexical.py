"""Pre-filtro lexical de notícias do mapa mental via porta FTS."""

from __future__ import annotations

import logging

logger = logging.getLogger("flowscope")


def consultar_indice_lexical(
    backend: object | None, ticker: str, max_candidatas: int
) -> set[str] | None:
    """Consulta o índice lexical e devolve as chaves curtas de notícia."""
    if backend is None:
        return None
    disponivel = getattr(backend, "disponivel", None)
    try:
        if callable(disponivel) and not disponivel():
            return None
        dados = backend.buscar(  # type: ignore[attr-defined]
            "/noticias",
            ticker,
            limite=max_candidatas * 10,
            deslocamento=0,
            arvore=None,
        )
    except Exception:
        logger.warning(
            "Falha no pré-filtro lexical de notícias; usando varredura legada",
            exc_info=True,
        )
        return None
    if not isinstance(dados, dict):
        return None
    return _chaves_dos_resultados(dados)


def _chaves_dos_resultados(dados: dict) -> set[str] | None:
    """Extrai as chaves curtas de notícia dos caminhos retornados pelo índice."""
    resultados = dados.get("resultados")
    if not isinstance(resultados, list):
        return None
    chaves: set[str] = set()
    for item in resultados:
        caminho = item.get("caminho") if isinstance(item, dict) else None
        if not isinstance(caminho, str):
            continue
        partes = [parte for parte in caminho.split("/") if parte]
        if len(partes) >= 3 and partes[0] == "noticias":
            chaves.add(partes[2])
    return chaves


__all__ = ["consultar_indice_lexical"]
