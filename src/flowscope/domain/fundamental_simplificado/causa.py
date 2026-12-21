"""Detecção determinística de causas de mudança no perfil simplificado."""

from __future__ import annotations

from enum import Enum

from flowscope.domain.fundamental_simplificado.fingerprint import hash_entradas
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)


class CausaMudancaSimplificada(str, Enum):
    """Causas padronizadas de mudança entre avaliações simplificadas."""

    CLASSIFICACAO = "classificacao"
    CRITERIOS = "criterios"
    DADOS_FINANCEIROS = "dados_financeiros"
    EVIDENCIAS_QUALITATIVAS = "evidencias_qualitativas"
    PRECO = "preco"
    OUTRA = "outra"


def _hash_financeiro(resultado: AvaliacaoSimplificada) -> str:
    """Calcula hash das entradas financeiras sem preço/data/qualitativos."""
    entradas = {
        chave: valor
        for chave, valor in resultado.entradas.items()
        if chave not in {"preco", "data_referencia"}
        and not chave.startswith("qualitativo")
    }
    return hash_entradas(entradas)


def _hash_qualitativo(resultado: AvaliacaoSimplificada) -> str:
    """Calcula hash das evidências qualitativas, se existirem."""
    entradas = {
        chave: valor
        for chave, valor in resultado.entradas.items()
        if chave.startswith("qualitativo")
    }
    return hash_entradas(entradas)


def _criterios(resultado: AvaliacaoSimplificada) -> tuple[object, ...]:
    """Retorna versão de perfil, schema e fingerprint da configuração."""
    return (
        resultado.perfil,
        resultado.config_fingerprint,
        resultado.schema_version,
    )


def _recomendacoes(resultado: AvaliacaoSimplificada) -> tuple[object, ...]:
    """Retorna recomendações e confianças das duas filosofias."""
    itens: list[object] = []
    for alvo in (resultado.resultado_graham, resultado.resultado_buffett):
        if alvo is None:
            itens.append(None)
        else:
            itens.append((alvo.recomendacao, alvo.confianca))
    return tuple(itens)


def detectar_causas_simplificadas(
    anterior: AvaliacaoSimplificada,
    atual: AvaliacaoSimplificada,
) -> tuple[CausaMudancaSimplificada, ...]:
    """Compara duas execuções em ordem determinística de causas."""
    causas: list[CausaMudancaSimplificada] = []
    if (anterior.classe, anterior.subtipo, anterior.setor) != (
        atual.classe,
        atual.subtipo,
        atual.setor,
    ):
        causas.append(CausaMudancaSimplificada.CLASSIFICACAO)
    if _criterios(anterior) != _criterios(atual):
        causas.append(CausaMudancaSimplificada.CRITERIOS)
    if _hash_financeiro(anterior) != _hash_financeiro(atual):
        causas.append(CausaMudancaSimplificada.DADOS_FINANCEIROS)
    if _hash_qualitativo(anterior) != _hash_qualitativo(atual):
        causas.append(CausaMudancaSimplificada.EVIDENCIAS_QUALITATIVAS)
    if (
        anterior.preco_referencia,
        anterior.data_referencia,
    ) != (atual.preco_referencia, atual.data_referencia):
        causas.append(CausaMudancaSimplificada.PRECO)
    if not causas and _recomendacoes(anterior) != _recomendacoes(atual):
        causas.append(CausaMudancaSimplificada.OUTRA)
    return tuple(causas)


def causa_principal_simplificada(
    anterior: AvaliacaoSimplificada,
    atual: AvaliacaoSimplificada,
) -> CausaMudancaSimplificada | None:
    """Retorna a primeira causa detectada, ou ``None`` sem mudança."""
    causas = detectar_causas_simplificadas(anterior, atual)
    return causas[0] if causas else None


__all__ = [
    "CausaMudancaSimplificada",
    "causa_principal_simplificada",
    "detectar_causas_simplificadas",
]
