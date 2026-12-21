"""Carregamento do mapa mental com o perfil configurado na aplicação."""

from __future__ import annotations

from typing import Any

from flowscope.application.fundamental.mapa_mental import (
    montar_arvore_mapa_com_avaliacao,
)
from flowscope.application.fundamental_simplificado.mapa_mental import (
    montar_arvore_mapa_com_avaliacao_simplificada,
)
from flowscope.application.fundamental_simplificado.perfis import (
    normalizar_perfil,
)
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    AvaliacaoSimplificada,
)
from flowscope.domain.mapa_mental import derivar_arvore, renderizar_markdown
from flowscope.presentation.gui.charts.mapa_mental_avaliacao import (
    _ler_mapa,
    ler_avaliacao_perfil,
)


def _perfil_configurado(avaliacao_store: object | None) -> str:
    """Obtém o perfil interno configurado, sem exibi-lo na interface."""
    return normalizar_perfil(
        getattr(avaliacao_store, "perfil_padrao", PERFIL_SIMPLIFICADO)
    )


def carregar_conteudo_mapa(
    ticker: str | None,
    store: object,
    avaliacao_store: object | None,
    texto_sem_mapa: str,
) -> tuple[Any, str]:
    """Carrega árvore e Markdown do mapa e da avaliação configurada."""
    if ticker is None:
        return None, ""
    mapa = _ler_mapa(store, ticker)
    resultado, historico = ler_avaliacao_perfil(
        avaliacao_store, ticker, _perfil_configurado(avaliacao_store)
    )
    if isinstance(resultado, AvaliacaoSimplificada):
        return montar_arvore_mapa_com_avaliacao_simplificada(
            mapa,
            resultado,
            historico,
            ticker,
            texto_sem_mapa if mapa is None else "",
        )
    if resultado is not None:
        return montar_arvore_mapa_com_avaliacao(
            mapa,
            resultado,
            historico,
            ticker,
            texto_sem_mapa if mapa is None else "",
        )
    if mapa is not None:
        return derivar_arvore(mapa), renderizar_markdown(mapa)
    return None, ""


__all__ = ["carregar_conteudo_mapa"]
