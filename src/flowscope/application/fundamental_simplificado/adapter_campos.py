"""Fachada de campos do adaptador simplificado."""

from flowscope.application.fundamental_simplificado.adapter_fundos import (
    ffo_12m,
    nav_ajustado,
    valor_margem,
)
from flowscope.application.fundamental_simplificado.adapter_identidade import (
    fontes,
    patrimonio,
    setor_subsetor,
    subtipo,
    tipo,
)
from flowscope.application.fundamental_simplificado.adapter_mercado import (
    dividendos_12m,
    dy,
    p_ffo,
    pvp,
    valor_mercado,
)

__all__ = [
    "dividendos_12m",
    "dy",
    "ffo_12m",
    "fontes",
    "nav_ajustado",
    "p_ffo",
    "patrimonio",
    "pvp",
    "setor_subsetor",
    "subtipo",
    "tipo",
    "valor_margem",
    "valor_mercado",
]
