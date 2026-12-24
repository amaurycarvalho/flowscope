"""Helpers compartilhados da validação de equivalência da Etapa 6."""

from __future__ import annotations

from flowscope.infrastructure.persistence.errors import PersistenceError

ERROS_LEITURA = (
    OSError,
    PersistenceError,
    ValueError,
    TypeError,
    KeyError,
    ArithmeticError,
)


def comparar_chaves(legado: dict, banco: dict) -> list[str]:
    """Compara os conjuntos de chaves legados e persistidos."""
    faltantes = sorted(set(legado) - set(banco), key=str)
    extras = sorted(set(banco) - set(legado), key=str)
    falhas: list[str] = []
    if faltantes:
        falhas.append(f"faltando no banco: {faltantes[:5]}")
    if extras:
        falhas.append(f"extras no banco: {extras[:5]}")
    return falhas


def iso_opcional(valor: object) -> str | None:
    """Converta a data opcional em ISO-8601."""
    if valor is None:
        return None
    iso = getattr(valor, "isoformat", None)
    return str(iso()) if callable(iso) else str(valor)


__all__ = ["ERROS_LEITURA", "comparar_chaves", "iso_opcional"]
