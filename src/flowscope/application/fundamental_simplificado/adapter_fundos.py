"""Derivações de fundos imobiliários no adaptador simplificado."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from flowscope.domain.fii import AnaliseFundamental

_ZERO = Decimal(0)


def valor_margem(analise: AnaliseFundamental, atributo: str) -> Decimal | None:
    """Lê o valor de uma margem de FII, se disponível e presente."""
    margens = analise.margens
    if margens is None:
        return None
    return getattr(margens, atributo).valor


def ffo_12m(analise: AnaliseFundamental) -> tuple[Decimal | None, tuple[str, ...]]:
    """Obtém FFO 12m do campo direto, da evidência ou de margem × receita."""
    metricas = analise.metricas
    if metricas is not None:
        direto = getattr(metricas, "ffo_12m", None)
        if direto is not None:
            return Decimal(str(direto)), ()
        for evidencia in getattr(metricas, "evidence", ()):
            inputs = getattr(evidencia, "inputs", None)
            if isinstance(inputs, Mapping) and "ffo_12m" in inputs:
                return Decimal(str(inputs["ffo_12m"])), ()
    margem = valor_margem(analise, "ffo_receita_12m")
    if margem is not None and analise.receita is not None and analise.receita > _ZERO:
        return (
            margem * analise.receita,
            ("FFO 12m derivado de margem FFO/Receita × receita.",),
        )
    return None, ()


def nav_ajustado(
    analise: AnaliseFundamental, subtipo_: str
) -> tuple[Decimal | None, bool]:
    """Calcula NAV ajustado parcial por haircut de vacância."""
    if subtipo_ not in ("tijolo", "hibrido") or analise.vacancia_media is None:
        return None, False
    base = analise.vp_cota
    if (
        base is None
        and analise.patrimonio is not None
        and analise.cotas is not None
        and analise.cotas > _ZERO
    ):
        base = analise.patrimonio / analise.cotas
    if base is None:
        return None, False
    haircut = min(max(analise.vacancia_media, _ZERO), Decimal(1))
    return base * (Decimal(1) - haircut), True


__all__ = ["ffo_12m", "nav_ajustado", "valor_margem"]
