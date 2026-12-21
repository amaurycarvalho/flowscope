"""Evolução histórica por perfil no Mapa Mental simplificado."""

from __future__ import annotations

import itertools
from collections.abc import Sequence

from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.causa import (
    detectar_causas_simplificadas,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)

_SEM_MUDANCAS = ["- Sem mudanças anteriores registradas."]


def _historico_do_perfil(
    resultado: AvaliacaoSimplificada,
    historico: Sequence[AvaliacaoSimplificada],
) -> list[AvaliacaoSimplificada]:
    """Filtra histórico do mesmo perfil e garante o resultado atual."""
    mesma_versao = [
        item
        for item in historico
        if isinstance(item, AvaliacaoSimplificada)
        and item.perfil == resultado.perfil
    ]
    if resultado not in mesma_versao:
        mesma_versao.append(resultado)
    return mesma_versao


def _linha_mudanca(
    anterior: AvaliacaoSimplificada,
    atual: AvaliacaoSimplificada,
    filosofia: Filosofia,
) -> str | None:
    """Monta uma linha de evolução, ou ``None`` sem mudança."""
    causas = detectar_causas_simplificadas(anterior, atual)
    if not causas:
        return None
    data = atual.data_referencia.isoformat() if atual.data_referencia else "N/A"
    rec_ant = anterior.recomendacao(filosofia)
    rec_nova = atual.recomendacao(filosofia)
    texto_ant = rec_ant.value if rec_ant else "N/A"
    texto_novo = rec_nova.value if rec_nova else "N/A"
    return (
        f"- {data}: {texto_ant} → {texto_novo} "
        f"(causa: {', '.join(c.value for c in causas)})"
    )


def linhas_evolucao(
    filosofia: Filosofia,
    resultado: AvaliacaoSimplificada,
    historico: Sequence[AvaliacaoSimplificada],
) -> list[str]:
    """Descreve mudanças apenas no mesmo perfil, sem misturar históricos."""
    mesma_versao = _historico_do_perfil(resultado, historico)
    if len(mesma_versao) <= 1:
        return list(_SEM_MUDANCAS)
    linhas = [
        linha
        for anterior, atual in itertools.pairwise(mesma_versao)
        if (linha := _linha_mudanca(anterior, atual, filosofia)) is not None
    ]
    return linhas or list(_SEM_MUDANCAS)


__all__ = ["linhas_evolucao"]
