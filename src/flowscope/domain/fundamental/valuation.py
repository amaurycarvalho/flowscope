"""Métodos versionados de valor intrínseco para o motor fundamentalista."""

from decimal import Decimal

VALUATION_VERSION = "GB_VALUATION_V1"
_TAXA_RETORNO_EXIGIDA = Decimal("0.12")


def valor_intrinseco_por_lpa(
    lpa: Decimal | None,
    *,
    taxa_retorno_exigida: Decimal = _TAXA_RETORNO_EXIGIDA,
) -> Decimal | None:
    """Capitaliza o LPA corrente pela taxa exigida, se ambos forem positivos."""
    if lpa is None or lpa <= 0 or taxa_retorno_exigida <= 0:
        return None
    return lpa / taxa_retorno_exigida


def taxa_retorno_exigida_padrao() -> Decimal:
    """Retorna a taxa exigida versionada do método de capitalização do LPA."""
    return _TAXA_RETORNO_EXIGIDA


__all__ = [
    "VALUATION_VERSION",
    "taxa_retorno_exigida_padrao",
    "valor_intrinseco_por_lpa",
]
