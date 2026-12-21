"""Predicados e conversões de tipos usados pelo codec."""

import types
from collections.abc import Mapping
from dataclasses import is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Union, get_args, get_origin


def _eh_tipo_colecao(origem: object, tipo: object) -> bool:
    """Indica se a dica representa list, set ou frozenset."""
    return origem in (list, set, frozenset) or tipo in (
        list,
        set,
        frozenset,
    )

def _eh_tipo_tupla(origem: object, tipo: object) -> bool:
    """Indica se a dica representa tuple."""
    return origem is tuple or tipo is tuple

def _eh_tipo_mapping(origem: object, tipo: object) -> bool:
    """Indica se a dica representa Mapping/dict."""
    return origem in (dict, Mapping) or tipo in (dict, Mapping)

def _eh_union(origem: object) -> bool:
    """Indica se a origem é Union ou o operador ``X | Y``."""
    return origem is Union or origem is types.UnionType

def _valor_compativel(tipo: object, valor: object) -> bool:
    """Indica se o valor corresponde aproximadamente ao tipo informado."""
    if tipo is Any:
        return True
    if is_dataclass(tipo):
        return isinstance(valor, tipo)
    if isinstance(tipo, type):
        if issubclass(tipo, Enum):
            return isinstance(valor, tipo)
        return isinstance(valor, tipo)
    origem = get_origin(tipo)
    if origem in (list, tuple, dict, Mapping, set, frozenset):
        return isinstance(valor, (list, tuple, dict, set, frozenset))
    if _eh_union(origem):
        return any(_valor_compativel(arg, valor) for arg in get_args(tipo))
    return True

def _formato_compativel(tipo: object, valor: object) -> bool:
    """Indica se o formato JSON do valor é compatível com o tipo."""
    if is_dataclass(tipo):
        return isinstance(valor, dict)
    if isinstance(tipo, type) and issubclass(tipo, Enum):
        return True
    if tipo is Decimal:
        return isinstance(valor, (str, int, float))
    if tipo in (date, datetime):
        return isinstance(valor, str)
    origem = get_origin(tipo)
    if _eh_tipo_mapping(origem, tipo):
        return isinstance(valor, dict)
    if _eh_tipo_colecao(origem, tipo) or _eh_tipo_tupla(origem, tipo):
        return isinstance(valor, list)
    return True

def _converter_colecao(tipo: object, origem: object, itens: list[object]) -> object:
    """Retorna a lista decodificada como list, set ou frozenset."""
    if origem in (set, frozenset) or tipo in (set, frozenset):
        if origem is frozenset or tipo is frozenset:
            return frozenset(itens)
        return set(itens)
    return itens
