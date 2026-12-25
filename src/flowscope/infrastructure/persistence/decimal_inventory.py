"""Registro de estratégia decimal e codec por campo."""

from __future__ import annotations

import math
from collections.abc import Iterable
from decimal import Decimal

from flowscope.infrastructure.persistence.decimal_core import (
    HybridDecimal,
    canonical_text,
    decode_hybrid,
    decode_integer,
    encode_hybrid,
    encode_integer,
    parse_text,
)
from flowscope.infrastructure.persistence.decimal_spec import (
    DecimalFieldSpec,
    DecimalStrategy,
)
from flowscope.infrastructure.persistence.errors import PersistenceDecimalError


class DecimalInventory:
    """Registro e verificação da estratégia decimal declarada por campo."""

    def __init__(self: DecimalInventory) -> None:
        """Inicializa o inventário vazio."""
        self._specs: dict[tuple[str, str], DecimalFieldSpec] = {}

    def register(self: DecimalInventory, spec: DecimalFieldSpec) -> None:
        """Registra um campo após validar sua estratégia e documentação."""
        spec.validate()
        chave = (spec.table, spec.field)
        if chave in self._specs:
            raise PersistenceDecimalError(
                f"Campo decimal registrado em duplicidade: {spec.key}"
            )
        self._specs[chave] = spec

    def get(self: DecimalInventory, table: str, field: str) -> DecimalFieldSpec:
        """Retorna a especificação registrada para a tabela e o campo."""
        try:
            return self._specs[(table, field)]
        except KeyError as exc:
            raise PersistenceDecimalError(
                f"Campo decimal sem estratégia registrada: {table}.{field}"
            ) from exc

    def matrix(self: DecimalInventory) -> list[dict[str, object]]:
        """Devolve a matriz documentável com todas as entradas registradas."""
        return [
            {
                "table": spec.table,
                "field": spec.field,
                "source": spec.source,
                "unit": spec.unit,
                "strategy": spec.normalized_strategy().value,
                "scale": spec.scale,
                "precision": spec.precision,
                "min_magnitude": spec.min_magnitude,
                "max_magnitude": spec.max_magnitude,
                "operations": list(spec.operations),
                "negative_allowed": spec.negative_allowed,
                "preserve_literal": spec.preserve_literal,
                "rounding_policy": spec.rounding_policy,
            }
            for spec in self._specs.values()
        ]

    def verify(
        self: DecimalInventory, required: Iterable[tuple[str, str]]
    ) -> None:
        """Falha se algum campo obrigatório estiver ausente do inventário."""
        faltantes = [
            f"{table}.{field}"
            for table, field in required
            if (table, field) not in self._specs
        ]
        if faltantes:
            raise PersistenceDecimalError(
                "Campos decimais sem estratégia no inventário: "
                + ", ".join(faltantes)
            )


def _encode_real(value: object) -> float:
    """Codifica um escore aproximado explicitamente classificado como REAL."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise PersistenceDecimalError(
            f"Valor inválido para campo REAL aproximado: {value!r}"
        )
    numero = float(value)
    if not math.isfinite(numero):
        raise PersistenceDecimalError(
            f"Valor não finito para campo REAL aproximado: {value!r}"
        )
    return numero


def _decode_real(stored: object) -> float:
    """Decodifica um campo REAL, rejeitando tipos inválidos."""
    if isinstance(stored, bool) or not isinstance(stored, (int, float)):
        raise PersistenceDecimalError(
            f"Valor REAL persistido inválido: {stored!r}"
        )
    return float(stored)


class DecimalCodec:
    """Conversor central usado por repositórios e importadores."""

    def __init__(
        self: DecimalCodec, inventory: DecimalInventory | None = None
    ) -> None:
        """Opcionalmente associa um inventário de estratégias por campo."""
        self._inventory = inventory

    def encode_spec(
        self: DecimalCodec, spec: DecimalFieldSpec, value: object
    ) -> int | str | HybridDecimal:
        """Codifica um valor conforme a estratégia da especificação."""
        spec.validate()
        estrategia = spec.normalized_strategy()
        if estrategia is DecimalStrategy.INTEGER_SCALED:
            return encode_integer(value, int(spec.scale or 0))
        if estrategia is DecimalStrategy.TEXT_CANONICAL:
            return canonical_text(value)
        if estrategia is DecimalStrategy.REAL:
            return _encode_real(value)
        return encode_hybrid(value, int(spec.scale or 0))

    def decode_spec(
        self: DecimalCodec, spec: DecimalFieldSpec, stored: object
    ) -> Decimal:
        """Decodifica um valor armazenado conforme a estratégia do campo."""
        spec.validate()
        estrategia = spec.normalized_strategy()
        if estrategia is DecimalStrategy.INTEGER_SCALED:
            return decode_integer(stored, int(spec.scale or 0))
        if estrategia is DecimalStrategy.TEXT_CANONICAL:
            return parse_text(stored)
        if estrategia is DecimalStrategy.REAL:
            return Decimal(str(_decode_real(stored)))
        return decode_hybrid(stored, int(spec.scale or 0))

    def encode(
        self: DecimalCodec, table: str, field: str, value: object
    ) -> object:
        """Codifica um valor usando a especificação registrada do campo."""
        return self.encode_spec(self._spec_for(table, field), value)

    def decode(
        self: DecimalCodec, table: str, field: str, stored: object
    ) -> Decimal:
        """Decodifica um valor usando a especificação registrada do campo."""
        return self.decode_spec(self._spec_for(table, field), stored)

    def _spec_for(
        self: DecimalCodec, table: str, field: str
    ) -> DecimalFieldSpec:
        """Resolve a especificação no inventário associado ao codec."""
        if self._inventory is None:
            raise PersistenceDecimalError(
                "Conversão por campo exige inventário decimal associado"
            )
        return self._inventory.get(table, field)


__all__ = [
    "DecimalCodec",
    "DecimalFieldSpec",
    "DecimalInventory",
    "DecimalStrategy",
]
