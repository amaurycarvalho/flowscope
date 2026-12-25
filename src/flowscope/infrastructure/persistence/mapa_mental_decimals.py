"""Matriz decimal do mapa mental e das avaliações qualitativas (Etapa 6).

A confiança do elemento do mapa é um escore aproximado da LLM e usa ``REAL``
com justificativa explícita. A confiança e o ``valor_rubrica`` das avaliações
qualitativas são decimais exatos e usam texto decimal canônico pelo componente
central, sem ``float`` e sem arredondamento silencioso.
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.decimal_inventory import (
    DecimalCodec,
    DecimalInventory,
)
from flowscope.infrastructure.persistence.decimal_spec import (
    DecimalFieldSpec,
    DecimalStrategy,
)

#: Tabela projetada dos elementos do mapa mental.
TABLE_ELEMENTO = "mapa_mental_elemento"

#: Tabela das avaliações qualitativas estruturadas.
TABLE_AVALIACAO = "avaliacao_qualitativa"


def _real(
    table: str,
    field: str,
    *,
    source: str,
    unit: str,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    operations: tuple[str, ...],
) -> DecimalFieldSpec:
    """Monta uma entrada REAL justificada para escore aproximado da LLM."""
    return DecimalFieldSpec(
        table=table,
        field=field,
        source=source,
        unit=unit,
        strategy=DecimalStrategy.REAL,
        scale=None,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    )


def _textual(
    table: str,
    field: str,
    *,
    source: str,
    unit: str,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    operations: tuple[str, ...],
) -> DecimalFieldSpec:
    """Monta uma entrada de texto decimal canônico exato da matriz."""
    return DecimalFieldSpec(
        table=table,
        field=field,
        source=source,
        unit=unit,
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    )


#: Campos decimais da capability ``persistencia-mapa-mental-chat``.
MAPA_MENTAL_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    _real(
        TABLE_ELEMENTO,
        "confianca",
        source="LLM/mapa mental",
        unit="fração (0..1)",
        precision="aproximada (escore subjetivo da LLM; justificativa: não é valor financeiro)",
        min_magnitude="0.4",
        max_magnitude="1.0",
        operations=("apresentacao",),
    ),
    _textual(
        TABLE_AVALIACAO,
        "confianca",
        source="LLM/avaliacao qualitativa",
        unit="fração (0..1)",
        precision="variável (Decimal exato do payload)",
        min_magnitude="0",
        max_magnitude="1",
        operations=("comparacao", "apresentacao"),
    ),
    _textual(
        TABLE_AVALIACAO,
        "valor_rubrica",
        source="LLM/avaliacao qualitativa",
        unit="pontos (0-100)",
        precision="variável (Decimal exato do payload)",
        min_magnitude="0",
        max_magnitude="100",
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
)


def default_mapa_mental_inventory() -> DecimalInventory:
    """Cria inventário novo com a matriz decimal da Etapa 6."""
    inventory = DecimalInventory()
    for spec in MAPA_MENTAL_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def mapa_mental_codec(
    inventory: DecimalInventory | None = None,
) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal da Etapa 6."""
    return DecimalCodec(inventory or default_mapa_mental_inventory())


def verificar_campos_obrigatorios(inventory: DecimalInventory) -> None:
    """Verifica que todo campo decimal proposto tem classificação/estratégia."""
    inventory.verify(
        (
            (TABLE_ELEMENTO, "confianca"),
            (TABLE_AVALIACAO, "confianca"),
            (TABLE_AVALIACAO, "valor_rubrica"),
        )
    )


__all__ = [
    "MAPA_MENTAL_DECIMAL_FIELDS",
    "TABLE_AVALIACAO",
    "TABLE_ELEMENTO",
    "default_mapa_mental_inventory",
    "mapa_mental_codec",
    "verificar_campos_obrigatorios",
]
