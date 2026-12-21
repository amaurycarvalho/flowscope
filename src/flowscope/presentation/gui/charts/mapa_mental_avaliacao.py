"""Leitura tolerante do mapa de IA e da avaliação fundamentalista."""

import logging

logger = logging.getLogger("flowscope")


def _ler_mapa(store: object, ticker: str) -> object | None:
    """Lê o mapa mental do cache, tolerando falhas."""
    try:
        return store.obter(ticker)  # type: ignore[attr-defined]
    except Exception:
        logger.warning(
            "Falha ao ler mapa mental de %s", ticker, exc_info=True
        )
        return None


def ler_avaliacao(
    fonte: object | None, ticker: str
) -> tuple[object | None, list]:
    """Lê resultado e histórico de avaliação do provedor injetado."""
    if fonte is None:
        return None, []
    try:
        return _ler_fonte_avaliacao(fonte, ticker)
    except Exception:
        logger.warning(
            "Falha ao ler avaliação fundamentalista de %s",
            ticker,
            exc_info=True,
        )
        return None, []


def _ler_fonte_avaliacao(
    fonte: object, ticker: str
) -> tuple[object | None, list]:
    """Despacha leitura para provedor callable ou com métodos."""
    if callable(fonte):
        return _normalizar_retorno_avaliacao(fonte(ticker))  # type: ignore[operator]
    resultado = None
    obter = getattr(fonte, "obter", None) or getattr(fonte, "ultima", None)
    if callable(obter):
        resultado = obter(ticker)
    historico_fn = getattr(fonte, "historico", None)
    historico = list(historico_fn(ticker) or []) if callable(historico_fn) else []
    return resultado, historico


def _normalizar_retorno_avaliacao(retorno: object) -> tuple[object | None, list]:
    """Normaliza retorno callable que pode ser resultado ou tupla."""
    if isinstance(retorno, tuple) and len(retorno) == 2:
        return retorno[0], list(retorno[1] or [])
    return retorno, []


def ler_avaliacao_perfil(
    fonte: object | None,
    ticker: str,
    perfil: str | None = None,
) -> tuple[object | None, list]:
    """Lê resultado e histórico do perfil selecionado, sem misturar perfis."""
    if fonte is None:
        return None, []
    obter_perfil = getattr(fonte, "obter_perfil", None)
    historico_perfil = getattr(fonte, "historico_perfil", None)
    if callable(obter_perfil) and perfil is not None:
        try:
            resultado = obter_perfil(ticker, perfil)
            historico = (
                list(historico_perfil(ticker, perfil) or [])
                if callable(historico_perfil)
                else []
            )
            return resultado, historico
        except Exception:
            logger.warning(
                "Falha ao ler avaliação fundamentalista de %s no perfil %s",
                ticker,
                perfil,
                exc_info=True,
            )
            return None, []
    return ler_avaliacao(fonte, ticker)
