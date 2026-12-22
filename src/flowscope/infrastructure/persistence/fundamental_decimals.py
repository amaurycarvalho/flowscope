"""Matriz decimal das observações fundamentalistas e codec central.

As entradas espelham a matriz medida e documentada em
``docs/misc/persistence.md``. A medição considerou o acervo real disponível
(225 arquivos, 7.345 observações, versões de schema 1, 2 e 3) e as fixtures
dos testes. Toda conversão passa pelo componente central de ``decimals.py``.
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

_TABLE = "fundamento_observacao"
_SOURCE = "FUNDAMENTOS"

#: Campos promovidos da observação fundamental, na ordem da projeção.
FUNDAMENTAL_PROJECTION_FIELDS: tuple[str, ...] = (
    "cotacao",
    "vp_cota",
    "p_vp",
    "p_l",
    "dividendos_12m_por_cota",
    "dividend_yield",
    "ultimo_dividendo_valor",
    "ffo_yield",
    "p_ffo",
    "ffo_12m",
    "ffo_3m",
    "lpa",
    "roe",
    "roic",
    "receita",
    "lucro_liquido",
    "ebit",
    "patrimonio",
    "cotas",
    "cotistas",
    "cap_rate",
    "vacancia_media",
    "qtd_imoveis",
    "shorts_pct",
)


def _scaled(
    field: str,
    *,
    unit: str,
    scale: int,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    negative_allowed: bool,
    operations: tuple[str, ...] = ("filtro", "ordenacao", "agregacao"),
) -> DecimalFieldSpec:
    """Monta uma entrada escalada da matriz fundamentalista."""
    return DecimalFieldSpec(
        table=_TABLE,
        field=field,
        source=_SOURCE,
        unit=unit,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=scale,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=negative_allowed,
        rounding_policy="none",
    )


def _textual(
    field: str,
    *,
    unit: str,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    negative_allowed: bool,
    operations: tuple[str, ...] = ("filtro", "ordenacao"),
) -> DecimalFieldSpec:
    """Monta uma entrada de texto canônico da matriz fundamentalista."""
    return DecimalFieldSpec(
        table=_TABLE,
        field=field,
        source=_SOURCE,
        unit=unit,
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=negative_allowed,
        preserve_literal=False,
        rounding_policy="none",
    )


#: Campos decimais/inteiros promovidos das observações fundamentalistas.
FUNDAMENTAL_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    _scaled(
        "cotacao",
        unit="BRL",
        scale=2,
        precision="2",
        min_magnitude="0.30",
        max_magnitude="468.39",
        negative_allowed=False,
    ),
    _textual(
        "vp_cota",
        unit="BRL",
        precision="variável (até 26 casas observadas)",
        min_magnitude="-1.18",
        max_magnitude="329.56",
        negative_allowed=True,
    ),
    _textual(
        "p_vp",
        unit="razão",
        precision="variável (até 28 casas observadas)",
        min_magnitude="-0.25",
        max_magnitude="11.53",
        negative_allowed=True,
    ),
    _textual(
        "p_l",
        unit="razão",
        precision="variável (até 27 casas observadas)",
        min_magnitude="-1378.54",
        max_magnitude="3477.11",
        negative_allowed=True,
    ),
    _textual(
        "dividendos_12m_por_cota",
        unit="BRL/cota",
        precision="variável (até 9 casas observadas)",
        min_magnitude="0.326",
        max_magnitude="33.765634477",
        negative_allowed=False,
        operations=("filtro", "ordenacao", "agregacao"),
    ),
    _textual(
        "dividend_yield",
        unit="fração",
        precision="variável (até 29 casas observadas)",
        min_magnitude="0",
        max_magnitude="0.413",
        negative_allowed=False,
    ),
    _textual(
        "ultimo_dividendo_valor",
        unit="BRL/cota",
        precision="variável (até 9 casas observadas)",
        min_magnitude="0",
        max_magnitude="7.0952",
        negative_allowed=False,
    ),
    _textual(
        "ffo_yield",
        unit="fração",
        precision="variável (até 4 casas observadas)",
        min_magnitude="-1.1492",
        max_magnitude="0.3776",
        negative_allowed=True,
    ),
    _textual(
        "p_ffo",
        unit="razão",
        precision="variável (até 27 casas observadas)",
        min_magnitude="2.648305084745762711864406780",
        max_magnitude="27.02702702702702702702702703",
        negative_allowed=True,
    ),
    _textual(
        "ffo_12m",
        unit="BRL",
        precision="não observado na medição",
        min_magnitude="não observado",
        max_magnitude="não observado",
        negative_allowed=True,
    ),
    _textual(
        "ffo_3m",
        unit="BRL",
        precision="não observado na medição",
        min_magnitude="não observado",
        max_magnitude="não observado",
        negative_allowed=True,
    ),
    _scaled(
        "lpa",
        unit="BRL/ação",
        scale=2,
        precision="2",
        min_magnitude="-2.72",
        max_magnitude="10.89",
        negative_allowed=True,
    ),
    _textual(
        "roe",
        unit="fração",
        precision="variável (até 3 casas observadas)",
        min_magnitude="-1.79",
        max_magnitude="2.085",
        negative_allowed=True,
    ),
    _textual(
        "roic",
        unit="fração",
        precision="variável (até 3 casas observadas)",
        min_magnitude="-0.131",
        max_magnitude="0.793",
        negative_allowed=True,
    ),
    _scaled(
        "receita",
        unit="BRL",
        scale=0,
        precision="0 (inteiro observado)",
        min_magnitude="0",
        max_magnitude="589940000000",
        negative_allowed=False,
    ),
    _scaled(
        "lucro_liquido",
        unit="BRL",
        scale=0,
        precision="0 (inteiro observado)",
        min_magnitude="55551000",
        max_magnitude="140421000000",
        negative_allowed=True,
    ),
    _scaled(
        "ebit",
        unit="BRL",
        scale=0,
        precision="0 (inteiro observado)",
        min_magnitude="-41918000",
        max_magnitude="262571000000",
        negative_allowed=True,
    ),
    _scaled(
        "patrimonio",
        unit="BRL",
        scale=2,
        precision="2",
        min_magnitude="-12236900000",
        max_magnitude="504698000000",
        negative_allowed=True,
    ),
    _scaled(
        "cotas",
        unit="quantidade",
        scale=4,
        precision="até 4 casas observadas",
        min_magnitude="200000",
        max_magnitude="15484700000",
        negative_allowed=False,
    ),
    _scaled(
        "cotistas",
        unit="quantidade",
        scale=0,
        precision="0",
        min_magnitude="86",
        max_magnitude="1570595",
        negative_allowed=False,
    ),
    _textual(
        "cap_rate",
        unit="fração",
        precision="variável (até 3 casas observadas)",
        min_magnitude="0",
        max_magnitude="1.045",
        negative_allowed=False,
    ),
    _textual(
        "vacancia_media",
        unit="fração",
        precision="variável (até 3 casas observadas)",
        min_magnitude="0",
        max_magnitude="1.0",
        negative_allowed=False,
    ),
    _scaled(
        "qtd_imoveis",
        unit="quantidade",
        scale=0,
        precision="0",
        min_magnitude="0",
        max_magnitude="108",
        negative_allowed=False,
    ),
    _textual(
        "shorts_pct",
        unit="fração",
        precision="variável (até 34 casas observadas)",
        min_magnitude="0.0000005710739182089659975736211363",
        max_magnitude="0.3426681703649577552100018242",
        negative_allowed=False,
    ),
)


def default_fundamental_inventory() -> DecimalInventory:
    """Cria um inventário novo com a matriz decimal fundamentalista."""
    inventory = DecimalInventory()
    for spec in FUNDAMENTAL_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def fundamental_codec(inventory: DecimalInventory | None = None) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal fundamentalista."""
    return DecimalCodec(inventory or default_fundamental_inventory())


__all__ = [
    "FUNDAMENTAL_DECIMAL_FIELDS",
    "FUNDAMENTAL_PROJECTION_FIELDS",
    "default_fundamental_inventory",
    "fundamental_codec",
]
