"""Helpers de comparação das avaliações qualitativas na equivalência."""

from __future__ import annotations

from flowscope.domain.fundamental.qualitative import AvaliacaoQualitativaIA
from flowscope.infrastructure.persistence.mapa_mental_equivalence_common import (
    iso_opcional,
)
from flowscope.infrastructure.persistence.qualitativas_codecs import (
    QualitativeCodec,
)
from flowscope.infrastructure.persistence.qualitativas_repository import (
    LinhaAvaliacaoQualitativa,
)


def campos_iguais(
    esperado: AvaliacaoQualitativaIA,
    atual: AvaliacaoQualitativaIA | None,
    linha: LinhaAvaliacaoQualitativa | None,
) -> bool:
    """Verifica igualdade dos campos não decimais/datas/evidências."""
    if atual is None or linha is None:
        return False
    return (
        _campos_payload(atual) == _campos_payload(esperado)
        and _campos_linha(linha) == _campos_linha_esperada(esperado)
    )


def datas_iguais(
    esperado: AvaliacaoQualitativaIA,
    atual: AvaliacaoQualitativaIA | None,
    linha: LinhaAvaliacaoQualitativa | None,
) -> bool:
    """Verifica datas no payload e nas colunas, distinguindo ausência."""
    if atual is None or linha is None:
        return False
    return (
        atual.data_referencia == esperado.data_referencia
        and atual.valido_ate == esperado.valido_ate
        and linha.data_referencia == iso_opcional(esperado.data_referencia)
        and linha.valido_ate == iso_opcional(esperado.valido_ate)
    )


def decimais_iguais(
    codec: QualitativeCodec,
    esperado: AvaliacaoQualitativaIA,
    atual: AvaliacaoQualitativaIA | None,
    linha: LinhaAvaliacaoQualitativa | None,
) -> bool:
    """Verifica payload e colunas canônicas dos decimais exatos."""
    if atual is None or linha is None:
        return False
    return (
        atual.confianca == esperado.confianca
        and atual.valor_rubrica == esperado.valor_rubrica
        and linha.confianca
        == codec.codificar_decimal("confianca", esperado.confianca)
        and linha.valor_rubrica
        == codec.codificar_decimal(
            "valor_rubrica", esperado.valor_rubrica
        )
    )


def projecao_evidencias_esperada(
    avaliacao: AvaliacaoQualitativaIA,
) -> tuple[tuple[object, ...], ...]:
    """Monta as evidências projetadas esperadas a partir do legado."""
    return tuple(
        (
            ordem,
            item.id_fonte,
            item.fonte,
            item.trecho,
            iso_opcional(item.data),
        )
        for ordem, item in enumerate(avaliacao.evidencias, start=1)
    )


def _campos_payload(avaliacao: AvaliacaoQualitativaIA) -> tuple[object, ...]:
    """Extrai os campos não decimais/datas/evidências da avaliação."""
    return (
        avaliacao.criterio,
        avaliacao.conclusao,
        avaliacao.fontes,
        avaliacao.premissas,
        avaliacao.limitacoes,
        avaliacao.modelo,
        avaliacao.prompt_version,
        avaliacao.recomendacao,
        avaliacao.contraditoria,
    )


def _campos_linha(linha: LinhaAvaliacaoQualitativa) -> tuple[object, ...]:
    """Extrai os campos textuais/indicador das colunas persistidas."""
    return (
        linha.modelo,
        linha.prompt_version,
        linha.recomendacao,
        bool(linha.contraditoria),
    )


def _campos_linha_esperada(
    avaliacao: AvaliacaoQualitativaIA,
) -> tuple[object, ...]:
    """Monta a tupla esperada das colunas a partir do legado."""
    return (
        avaliacao.modelo,
        avaliacao.prompt_version,
        avaliacao.recomendacao,
        avaliacao.contraditoria,
    )


__all__ = [
    "campos_iguais",
    "datas_iguais",
    "decimais_iguais",
    "projecao_evidencias_esperada",
]
