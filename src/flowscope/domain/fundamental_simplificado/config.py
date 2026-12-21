"""Configuração versionada do perfil Graham/Buffett Simplificados."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, fields
from decimal import Decimal

from flowscope.domain.fundamental_simplificado.models_dados import (
    PERFIL_SIMPLIFICADO,
)

COBERTURA_MINIMA = Decimal("0.40")
CONFIANCA_ALTA = Decimal("0.80")
CONFIANCA_MEDIA = Decimal("0.60")
CONFIANCA_BAIXA = Decimal("0.40")
MINIMO_CRITERIOS_AVALIADOS = 2


@dataclass(frozen=True)
class ParametrosSimplificados:
    """Parâmetros versionados do perfil simplificado."""

    perfil: str = PERFIL_SIMPLIFICADO
    taxa_exigida: Decimal = Decimal("0.12")
    validade_dias: int = 365
    cobertura_minima: Decimal = COBERTURA_MINIMA
    confianca_alta: Decimal = CONFIANCA_ALTA
    confianca_media: Decimal = CONFIANCA_MEDIA
    confianca_baixa: Decimal = CONFIANCA_BAIXA
    minimo_criterios_avaliados: int = MINIMO_CRITERIOS_AVALIADOS
    qualidade_minima_graham: Decimal = Decimal(60)
    qualidade_minima_buffett: Decimal = Decimal(75)
    preco_minimo: Decimal = Decimal(75)
    preco_excepcional_graham: Decimal = Decimal(90)
    excelente_minimo: Decimal = Decimal(90)
    div_liquida_pl_maxima: Decimal = Decimal("1.5")
    div_liquida_ebitda_maxima: Decimal = Decimal("4.0")

    def fingerprint(self: ParametrosSimplificados) -> str:
        """Calcula a impressão digital determinística da configuração."""
        partes = [
            f"{campo.name}={getattr(self, campo.name)!r}"
            for campo in fields(self)
        ]
        return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()


GB_SIMPLE_V1 = ParametrosSimplificados()


def parametros_do_perfil(
    perfil: str = PERFIL_SIMPLIFICADO,
) -> ParametrosSimplificados:
    """Retorna os parâmetros versionados do perfil informado."""
    if perfil == PERFIL_SIMPLIFICADO:
        return GB_SIMPLE_V1
    raise ValueError(f"Perfil simplificado desconhecido: {perfil}")


__all__ = [
    "COBERTURA_MINIMA",
    "CONFIANCA_ALTA",
    "CONFIANCA_BAIXA",
    "CONFIANCA_MEDIA",
    "GB_SIMPLE_V1",
    "MINIMO_CRITERIOS_AVALIADOS",
    "ParametrosSimplificados",
    "parametros_do_perfil",
]
