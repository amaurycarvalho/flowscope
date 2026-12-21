"""Decodificação tipada de valores do resultado."""

from collections.abc import Mapping
from dataclasses import is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, get_args, get_origin, get_type_hints

from flowscope.domain.fundamental.codec_marcadores import (
    _decode_any,
    _nomes_campos,
)
from flowscope.domain.fundamental.codec_tipos_comuns import (
    _converter_colecao,
    _eh_tipo_colecao,
    _eh_tipo_mapping,
    _eh_tipo_tupla,
    _eh_union,
    _formato_compativel,
)


def _decode_typed(tipo: object, valor: object) -> object:
    """Decodifica um valor conforme a dica de tipo declarada."""
    if valor is None:
        return None
    origem = get_origin(tipo)
    if _eh_union(origem):
        return _decode_union(tipo, valor)
    if _eh_tipo_colecao(origem, tipo):
        return _decode_colecao_typed(tipo, origem, valor)
    if _eh_tipo_tupla(origem, tipo):
        return _decode_tuple(tipo, valor)
    if _eh_tipo_mapping(origem, tipo):
        return _decode_mapping(tipo, valor)
    return _decode_scalar_typed(tipo, valor)

def _decode_colecao_typed(tipo: object, origem: object, valor: object) -> object:
    """Decodifica list/set/frozenset conforme tipo do item."""
    args = get_args(tipo)
    item_tipo = args[0] if args else Any
    itens = [_decode_typed(item_tipo, item) for item in valor]  # type: ignore[union-attr]
    return _converter_colecao(tipo, origem, itens)

def _decode_scalar_typed(tipo: object, valor: object) -> object:
    """Decodifica escalares, Enum, dataclass e valores dinâmicos."""
    if isinstance(tipo, type) and issubclass(tipo, Enum):
        return tipo(valor)
    if tipo is Decimal:
        return Decimal(str(valor))
    if tipo is datetime:
        return datetime.fromisoformat(str(valor))
    if tipo is date:
        return date.fromisoformat(str(valor))
    if is_dataclass(tipo):
        return _decode_dataclass(tipo, valor)  # type: ignore[arg-type]
    if tipo is Any:
        return _decode_any(valor)
    return valor

def _decode_union(tipo: object, valor: object) -> object:
    """Decodifica Union tentando o tipo compatível com o formato do valor."""
    opcoes = [arg for arg in get_args(tipo) if arg is not type(None)]
    for opcao in opcoes:
        if _formato_compativel(opcao, valor):
            try:
                return _decode_typed(opcao, valor)
            except (KeyError, TypeError, ValueError):
                continue
    return _decode_any(valor)

def _decode_tuple(tipo: object, valor: object) -> tuple[object, ...]:
    """Decodifica lista JSON em tupla com tipos posicionais ou variádicos."""
    args = get_args(tipo)
    if len(args) == 2 and args[1] is Ellipsis:
        return tuple(_decode_typed(args[0], item) for item in valor)  # type: ignore[union-attr]
    if args:
        return tuple(
            _decode_typed(args[indice] if indice < len(args) else Any, item)
            for indice, item in enumerate(valor)  # type: ignore[arg-type]
        )
    return tuple(_decode_any(item) for item in valor)  # type: ignore[union-attr]

def _decode_mapping(tipo: object, valor: object) -> dict[object, object]:
    """Decodifica dicionário JSON conforme tipos de chave e valor."""
    args = get_args(tipo)
    chave_tipo = args[0] if args else Any
    valor_tipo = args[1] if len(args) >= 2 else Any
    resultado: dict[object, object] = {}
    for chave, item in valor.items():  # type: ignore[union-attr]
        chave_decodificada = _decode_chave(chave_tipo, chave)
        resultado[chave_decodificada] = _decode_typed(valor_tipo, item)
    return resultado

def _decode_chave(tipo: object, chave: object) -> object:
    """Decodifica uma chave de mapeamento quando não é string."""
    if tipo in (Any, str):
        return chave
    try:
        return _decode_typed(tipo, chave)
    except (TypeError, ValueError):
        return chave

def _decode_dataclass(tipo: type, valor: Mapping[str, object]) -> object:
    """Reconstrói um dataclass a partir do dicionário codificado."""
    hints = get_type_hints(tipo)
    nomes = set(_nomes_campos(tipo))
    kwargs = {
        chave: _decode_typed(hints.get(chave, Any), item)
        for chave, item in valor.items()
        if chave in nomes
    }
    return tipo(**kwargs)
