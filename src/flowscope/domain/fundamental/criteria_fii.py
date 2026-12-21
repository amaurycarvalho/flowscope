"""Critérios determinísticos de FIIs, FIAGROs e FIINFRAs."""

from flowscope.domain.fundamental.criteria_fiagro import (
    criterios_fiagro,
    criterios_fiagro_buffett,
)
from flowscope.domain.fundamental.criteria_fii_papel import (
    criterios_fii_papel_buffett,
    criterios_fii_papel_graham,
)
from flowscope.domain.fundamental.criteria_fii_tijolo import (
    criterios_fii_tijolo_buffett,
    criterios_fii_tijolo_graham,
)

__all__ = [
    "criterios_fiagro",
    "criterios_fiagro_buffett",
    "criterios_fii_papel_buffett",
    "criterios_fii_papel_graham",
    "criterios_fii_tijolo_buffett",
    "criterios_fii_tijolo_graham",
]
