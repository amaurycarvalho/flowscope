"""Matriz decimal do domínio ``documentos_noticias`` e codec central.

Os valores de guidance (mínimo e máximo por cota) são campos financeiros e são
persistidos em texto decimal canônico exato, sem arredondamento silencioso. A
confiança das inferências é um escore aproximado produzido pela LLM; usa REAL
com justificativa explícita na matriz, sem se confundir com valor financeiro.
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

#: Tabela das avaliações de guidance por documento.
TABLE_GUIDANCE = "guidance_avaliacao"

#: Tabela dos itens inferidos de direitos e obrigações.
TABLE_INFERENCIA = "direitos_obrigacoes_inferencia"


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
    """Monta uma entrada de texto decimal canônico da matriz."""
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


#: Matriz decimal do domínio documentos/notícias e avaliações.
DOCUMENTOS_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    _textual(
        TABLE_GUIDANCE,
        "valor_min",
        source="guidance/RG",
        unit="BRL/cota",
        precision="variável (até 4 casas observadas no legado)",
        min_magnitude="0.004",
        max_magnitude="1.75",
        operations=("comparacao", "apresentacao"),
    ),
    _textual(
        TABLE_GUIDANCE,
        "valor_max",
        source="guidance/RG",
        unit="BRL/cota",
        precision="variável (até 4 casas observadas no legado)",
        min_magnitude="0.004",
        max_magnitude="1.75",
        operations=("comparacao", "apresentacao"),
    ),
    _real(
        TABLE_INFERENCIA,
        "confianca",
        source="LLM/inferencia",
        unit="fração (0..1)",
        precision="aproximada (escore da LLM; justificativa: não é valor financeiro)",
        min_magnitude="0",
        max_magnitude="1",
        operations=("apresentacao",),
    ),
)


def default_documentos_inventory() -> DecimalInventory:
    """Cria um inventário novo com a matriz decimal de documentos/notícias."""
    inventory = DecimalInventory()
    for spec in DOCUMENTOS_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def documentos_codec(
    inventory: DecimalInventory | None = None,
) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal de documentos/notícias."""
    return DecimalCodec(inventory or default_documentos_inventory())


def verificar_campos_obrigatorios(inventory: DecimalInventory) -> None:
    """Verifica que todos os campos decimais propostos têm classificação."""
    inventory.verify(
        (
            (TABLE_GUIDANCE, "valor_min"),
            (TABLE_GUIDANCE, "valor_max"),
            (TABLE_INFERENCIA, "confianca"),
        )
    )


__all__ = [
    "DOCUMENTOS_DECIMAL_FIELDS",
    "TABLE_GUIDANCE",
    "TABLE_INFERENCIA",
    "default_documentos_inventory",
    "documentos_codec",
    "verificar_campos_obrigatorios",
]
