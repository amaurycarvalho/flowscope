"""Matriz decimal dos resultados de performance (Etapa 7).

Retornos, retorno do índice e excesso em pontos percentuais são valores
aproximados admitidos pela matriz decimal e usam ``REAL`` com justificativa
explícita, unidade e magnitude documentadas; nunca são convertidos para
``TEXT``. Observações e flags são inteiros e não pertencem a esta matriz.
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

#: Tabela normalizada dos tickers do snapshot corrente de performance.
TABLE_SNAPSHOT_TICKER = "performance_snapshot_ticker"

#: Tabela normalizada dos tickers do cache pré-calculado de performance.
TABLE_CACHE_TICKER = "performance_cache_ticker"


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
    negative_allowed: bool,
) -> DecimalFieldSpec:
    """Monta uma entrada REAL justificada para resultado aproximado."""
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
        negative_allowed=negative_allowed,
        preserve_literal=False,
        rounding_policy="none",
    )


def _fields_for(table: str) -> tuple[DecimalFieldSpec, ...]:
    """Monta os campos de retorno/excesso de uma tabela de tickers."""
    return (
        _real(
            table,
            "ticker_return",
            source="performance/B3",
            unit="percentual (retorno acumulado)",
            precision="aproximada (float calculado pelo domínio)",
            min_magnitude="-100",
            max_magnitude="1000",
            operations=("exibicao", "ordenacao", "comparacao"),
            negative_allowed=True,
        ),
        _real(
            table,
            "index_return",
            source="performance/índice",
            unit="percentual (retorno acumulado do índice)",
            precision="aproximada (float calculado pelo domínio)",
            min_magnitude="-100",
            max_magnitude="1000",
            operations=("exibicao", "comparacao"),
            negative_allowed=True,
        ),
        _real(
            table,
            "excess_pp",
            source="performance/excesso",
            unit="pontos percentuais",
            precision="aproximada (diferença entre retornos calculados)",
            min_magnitude="-1000",
            max_magnitude="1000",
            operations=("exibicao", "ordenacao", "comparacao"),
            negative_allowed=True,
        ),
    )


#: Campos decimais da capability ``performance-index-panel``.
PERFORMANCE_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    *_fields_for(TABLE_SNAPSHOT_TICKER),
    *_fields_for(TABLE_CACHE_TICKER),
)


def default_performance_inventory() -> DecimalInventory:
    """Cria inventário novo com a matriz decimal de performance."""
    inventory = DecimalInventory()
    for spec in PERFORMANCE_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def performance_codec(
    inventory: DecimalInventory | None = None,
) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal de performance."""
    return DecimalCodec(inventory or default_performance_inventory())


def verificar_campos_obrigatorios(inventory: DecimalInventory) -> None:
    """Verifica que todo campo decimal de performance tem classificação."""
    inventory.verify(
        (
            (TABLE_SNAPSHOT_TICKER, "ticker_return"),
            (TABLE_SNAPSHOT_TICKER, "index_return"),
            (TABLE_SNAPSHOT_TICKER, "excess_pp"),
            (TABLE_CACHE_TICKER, "ticker_return"),
            (TABLE_CACHE_TICKER, "index_return"),
            (TABLE_CACHE_TICKER, "excess_pp"),
        )
    )


__all__ = [
    "PERFORMANCE_DECIMAL_FIELDS",
    "TABLE_CACHE_TICKER",
    "TABLE_SNAPSHOT_TICKER",
    "default_performance_inventory",
    "performance_codec",
    "verificar_campos_obrigatorios",
]
