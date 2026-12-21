"""Codificação tipada de valores do resultado."""

from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, get_args, get_origin, get_type_hints

from flowscope.domain.fundamental.codec_marcadores import (
    _encode_any,
)
from flowscope.domain.fundamental.codec_tipos_comuns import (
    _eh_tipo_colecao,
    _eh_tipo_mapping,
    _eh_tipo_tupla,
    _eh_union,
    _valor_compativel,
)


def _encode_typed(tipo: object, valor: object) -> object:
    """Codifica um valor conforme a dica de tipo declarada."""
    if valor is None:
        return None
    origem = get_origin(tipo)
    if _eh_union(origem):
        return _encode_union(tipo, valor)
    if _eh_tipo_colecao(origem, tipo):
        return _encode_colecao_typed(tipo, valor)
    if _eh_tipo_tupla(origem, tipo):
        return _encode_tuple(tipo, valor)
    if _eh_tipo_mapping(origem, tipo):
        return _encode_mapping(tipo, valor)
    return _encode_scalar_typed(tipo, valor)

def _encode_colecao_typed(tipo: object, valor: object) -> object:
    """Codifica list/set/frozenset conforme tipo do item."""
    args = get_args(tipo)
    item_tipo = args[0] if args else Any
    return [_encode_typed(item_tipo, item) for item in valor]  # type: ignore[union-attr]

def _encode_dataclass_typed(tipo: type, valor: object) -> object:
    """Codifica dataclass usando as dicas de tipo de seus campos."""
    hints = get_type_hints(tipo)
    return {
        campo.name: _encode_typed(
            hints.get(campo.name, Any), getattr(valor, campo.name)
        )
        for campo in fields(tipo)
    }

def _encode_scalar_typed(tipo: object, valor: object) -> object:
    """Codifica valores escalares, Enum e dataclass."""
    if isinstance(tipo, type) and issubclass(tipo, Enum):
        return valor.value  # type: ignore[attr-defined]
    if tipo is Decimal:
        return str(valor)
    if tipo is datetime:
        return valor.isoformat()  # type: ignore[union-attr]
    if tipo is date:
        return valor.isoformat()  # type: ignore[union-attr]
    if is_dataclass(tipo):
        return _encode_dataclass_typed(tipo, valor)
    return _encode_any(valor)

def _encode_union(tipo: object, valor: object) -> object:
    """Codifica valor de Union escolhendo o tipo compatível."""
    opcoes = [arg for arg in get_args(tipo) if arg is not type(None)]
    for opcao in opcoes:
        if _valor_compativel(opcao, valor):
            return _encode_typed(opcao, valor)
    return _encode_any(valor)

def _encode_tuple(tipo: object, valor: object) -> object:
    """Codifica tupla preservando itens e tipos quando disponíveis."""
    args = get_args(tipo)
    if len(args) == 2 and args[1] is Ellipsis:
        return [_encode_typed(args[0], item) for item in valor]  # type: ignore[union-attr]
    if args:
        return [
            _encode_typed(args[indice] if indice < len(args) else Any, item)
            for indice, item in enumerate(valor)  # type: ignore[arg-type]
        ]
    return [_encode_any(item) for item in valor]  # type: ignore[union-attr]

def _encode_mapping(tipo: object, valor: object) -> object:
    """Codifica mapeamento usando os tipos de chave e valor declarados."""
    args = get_args(tipo)
    valor_tipo = args[1] if len(args) >= 2 else Any
    chave_tipo = args[0] if args else Any
    resultado: dict[str, object] = {}
    for chave in sorted(valor, key=lambda item: str(item)):  # type: ignore[arg-type]
        chave_codificada = _encode_typed(chave_tipo, chave)
        resultado[str(chave_codificada)] = _encode_typed(
            valor_tipo, valor[chave]  # type: ignore[index]
        )
    return resultado
