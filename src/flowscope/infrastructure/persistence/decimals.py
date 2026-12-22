"""Fachada pública da conversão decimal e da matriz por campo.

Os repositórios e importadores importam daqui, enquanto a implementação fica
dividida entre :mod:`decimal_core` (conversão exata) e
:mod:`decimal_inventory` (estratégia por campo).
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.decimal_core import (
    INT64_MAX,
    INT64_MIN,
    HybridDecimal,
    canonical_text,
    coerce_decimal,
    decode_hybrid,
    decode_integer,
    encode_hybrid,
    encode_integer,
    hybrid_is_consistent,
    literal_text,
    parse_text,
    round_decimal,
)
from flowscope.infrastructure.persistence.decimal_inventory import (
    DecimalCodec,
    DecimalInventory,
)
from flowscope.infrastructure.persistence.decimal_spec import (
    DecimalFieldSpec,
    DecimalStrategy,
)

__all__ = [
    "INT64_MAX",
    "INT64_MIN",
    "DecimalCodec",
    "DecimalFieldSpec",
    "DecimalInventory",
    "DecimalStrategy",
    "HybridDecimal",
    "canonical_text",
    "coerce_decimal",
    "decode_hybrid",
    "decode_integer",
    "encode_hybrid",
    "encode_integer",
    "hybrid_is_consistent",
    "literal_text",
    "parse_text",
    "round_decimal",
]
