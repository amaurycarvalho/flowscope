"""Matriz decimal do snapshot de direitos/obrigações e codec central.

Os decimais da carteira ficam no payload JSON em texto canônico exato, sem
passar por ``float``. A medição do acervo real (44 arquivos, 948 títulos e 1
agregado) observou todas as grandezas com zero casas decimais; ainda assim a
estratégia é ``text_canonical`` para preservar precisão variável futura sem
arredondamento silencioso.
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

_TABLE = "direitos_obrigacoes_snapshot"
_SOURCE = "CVM/B3/FRE/FII/SECURIT"

#: Campos decimais persistidos no payload da carteira de títulos.
RIGHTS_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    DecimalFieldSpec(
        table=_TABLE,
        field="titulo_quantidade",
        source=_SOURCE,
        unit="quantidade",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (0 casas observadas)",
        min_magnitude="0",
        max_magnitude="1000000000",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table=_TABLE,
        field="titulo_valor",
        source=_SOURCE,
        unit="BRL",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (0 casas observadas)",
        min_magnitude="-1",
        max_magnitude="466688152969096",
        operations=("filtro", "ordenacao"),
        negative_allowed=True,
        preserve_literal=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table=_TABLE,
        field="titulo_saldo_devedor",
        source=_SOURCE,
        unit="BRL",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (0 casas observadas)",
        min_magnitude="0",
        max_magnitude="1372737364410",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table=_TABLE,
        field="titulo_valor_posicao",
        source=_SOURCE,
        unit="BRL",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="não observado na medição",
        min_magnitude="não observado",
        max_magnitude="não observado",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table=_TABLE,
        field="titulo_ltv",
        source=_SOURCE,
        unit="percentual",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="não observado na medição",
        min_magnitude="não observado",
        max_magnitude="não observado",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    ),
    DecimalFieldSpec(
        table=_TABLE,
        field="agregado_valor",
        source=_SOURCE,
        unit="BRL",
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision="variável (0 casas observadas)",
        min_magnitude="920865738",
        max_magnitude="920865738",
        operations=("filtro", "ordenacao"),
        negative_allowed=False,
        preserve_literal=False,
        rounding_policy="none",
    ),
)


def default_rights_inventory() -> DecimalInventory:
    """Cria um inventário novo com a matriz decimal de direitos."""
    inventory = DecimalInventory()
    for spec in RIGHTS_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def rights_codec(inventory: DecimalInventory | None = None) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal de direitos."""
    return DecimalCodec(inventory or default_rights_inventory())


__all__ = [
    "RIGHTS_DECIMAL_FIELDS",
    "default_rights_inventory",
    "rights_codec",
]
