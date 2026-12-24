"""Modelo de estratégia e especificação decimal por campo."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from flowscope.infrastructure.persistence.errors import PersistenceDecimalError


class DecimalStrategy(str, Enum):
    """Estratégias de persistência decimal suportadas por campo."""

    INTEGER_SCALED = "integer_scaled"
    TEXT_CANONICAL = "text_canonical"
    HYBRID = "hybrid"
    REAL = "real"


def _validate_scale(scale: object) -> int:
    """Valida uma escala inteira não negativa."""
    if not isinstance(scale, int) or isinstance(scale, bool) or scale < 0:
        raise PersistenceDecimalError(f"Escala decimal inválida: {scale!r}")
    return scale


@dataclass(frozen=True)
class DecimalFieldSpec:
    """Entrada da matriz/inventário decimal por campo."""

    table: str
    field: str
    source: str = ""
    unit: str = ""
    strategy: DecimalStrategy | str | None = None
    scale: int | None = None
    precision: str = ""
    min_magnitude: str = ""
    max_magnitude: str = ""
    operations: tuple[str, ...] = ()
    negative_allowed: bool = True
    preserve_literal: bool = False
    rounding_policy: str = "none"

    def normalized_strategy(self: DecimalFieldSpec) -> DecimalStrategy:
        """Retorna a estratégia validada como enum."""
        if isinstance(self.strategy, DecimalStrategy):
            return self.strategy
        if isinstance(self.strategy, str):
            try:
                return DecimalStrategy(self.strategy)
            except ValueError as exc:
                raise PersistenceDecimalError(
                    f"Estratégia decimal inválida para {self.key}: {self.strategy}"
                ) from exc
        raise PersistenceDecimalError(
            f"Campo decimal sem estratégia definida: {self.key}"
        )

    @property
    def key(self: DecimalFieldSpec) -> str:
        """Identificador ``tabela.campo`` da entrada na matriz."""
        return f"{self.table}.{self.field}"

    def validate(self: DecimalFieldSpec) -> None:
        """Valida preenchimento obrigatório, escala e coerência da estratégia."""
        self._validate_identity()
        estrategia = self.normalized_strategy()
        self._validate_scale(estrategia)
        if estrategia is DecimalStrategy.HYBRID and not self.preserve_literal:
            raise PersistenceDecimalError(
                f"Campo híbrido {self.key} deve declarar preservação da literal"
            )

    def _validate_identity(self: DecimalFieldSpec) -> None:
        """Exige tabela, campo, fonte, unidade e política de arredondamento."""
        obrigatorios = {
            "table": self.table,
            "field": self.field,
            "source": self.source,
            "unit": self.unit,
            "rounding_policy": self.rounding_policy,
        }
        for nome, valor in obrigatorios.items():
            if not isinstance(valor, str) or not valor.strip():
                raise PersistenceDecimalError(
                    f"Campo decimal {self.key or self.field} sem {nome} declarado"
                )

    def _validate_scale(self: DecimalFieldSpec, estrategia: DecimalStrategy) -> None:
        """Exige escala inteira não negativa para estratégias escaladas."""
        if estrategia in (
            DecimalStrategy.INTEGER_SCALED,
            DecimalStrategy.HYBRID,
        ):
            if self.scale is None or isinstance(self.scale, bool):
                raise PersistenceDecimalError(
                    f"Campo decimal {self.key} sem escala declarada"
                )
            _validate_scale(self.scale)


__all__ = ["DecimalFieldSpec", "DecimalStrategy"]
