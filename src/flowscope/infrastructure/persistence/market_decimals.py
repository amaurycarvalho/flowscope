"""Matriz decimal do domínio de mercado e codecs centrais.

As entradas espelham a seção "Matriz decimal de mercado" de
``docs/misc/persistence.md``. Toda conversão passa pelo componente central de
``decimals.py``; nenhum repositório converte decimal por conta própria.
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

_SOURCE = "B3"
_BRL = "BRL"
_QUANTIDADE = "quantidade"

#: Campos decimais/inteiros do domínio de mercado registrados no inventário.
MARKET_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="preco_minimo",
        source=_SOURCE,
        unit=_BRL,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="preco_maximo",
        source=_SOURCE,
        unit=_BRL,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="preco_medio",
        source=_SOURCE,
        unit=_BRL,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="preco_ultimo",
        source=_SOURCE,
        unit=_BRL,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="volume_financeiro",
        source=_SOURCE,
        unit=_BRL,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0",
        max_magnitude="37900000000.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="qtd_negocios",
        source=_SOURCE,
        unit=_QUANTIDADE,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=0,
        precision="0",
        min_magnitude="0",
        max_magnitude="2147483647",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="cotacao_diaria",
        field="qtd_instrumentos",
        source=_SOURCE,
        unit=_QUANTIDADE,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=0,
        precision="0",
        min_magnitude="0",
        max_magnitude="2147483647",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="indice_fechamento",
        field="fechamento",
        source=_SOURCE,
        unit="pontos",
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=2,
        precision="2",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="indice_carteira_item",
        field="qtd_teorica",
        source=_SOURCE,
        unit=_QUANTIDADE,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=0,
        precision="0",
        min_magnitude="0",
        max_magnitude="25884437336",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="indice_carteira_item",
        field="participacao",
        source=_SOURCE,
        unit="percentual",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (até 3 casas observadas)",
        min_magnitude="0",
        max_magnitude="100",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=True,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="short_interest",
        field="acoes_alugadas",
        source=_SOURCE,
        unit=_QUANTIDADE,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=0,
        precision="0",
        min_magnitude="0",
        max_magnitude="194503553",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table="provento",
        field="valor_por_unidade",
        source="B3/Fundamentus/BDR",
        unit="BRL/unidade",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (até 5 casas observadas)",
        min_magnitude="0",
        max_magnitude="1000",
        operations=("filtro", "ordenacao", "agregacao"),
        negative_allowed=False,
        preserve_literal=True,
        rounding_policy="none",
    ),
)


def default_market_inventory() -> DecimalInventory:
    """Cria um inventário novo com todas as entradas da matriz de mercado."""
    inventory = DecimalInventory()
    for spec in MARKET_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def market_codec(inventory: DecimalInventory | None = None) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal de mercado."""
    return DecimalCodec(inventory or default_market_inventory())


__all__ = [
    "MARKET_DECIMAL_FIELDS",
    "default_market_inventory",
    "market_codec",
]
