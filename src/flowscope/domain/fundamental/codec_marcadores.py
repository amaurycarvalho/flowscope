"""Marcadores JSON de tipos especiais para o codec do resultado."""

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum


def _encode_marcador_decimal(valor: object) -> object:
    """Codifica Decimal em marcador JSON preservando precisão."""
    return {"$tipo": "decimal", "valor": str(valor)}

def _encode_marcador_datetime(valor: object) -> object:
    """Codifica datetime em marcador JSON ISO."""
    return {"$tipo": "datetime", "valor": valor.isoformat()}  # type: ignore[attr-defined]

def _encode_marcador_date(valor: object) -> object:
    """Codifica date em marcador JSON ISO."""
    return {"$tipo": "date", "valor": valor.isoformat()}  # type: ignore[attr-defined]

def _encode_marcador_enum(valor: object) -> object:
    """Codifica Enum com caminho da classe e valor."""
    return {
        "$tipo": "enum",
        "classe": f"{type(valor).__module__}.{type(valor).__qualname__}",
        "valor": valor.value,  # type: ignore[attr-defined]
    }

def _encode_marcador_mapping(valor: object) -> object:
    """Codifica mapeamento dinâmico recursivamente."""
    return {
        str(chave): _encode_any(item)
        for chave, item in valor.items()  # type: ignore[attr-defined]
    }

def _encode_marcador_tuple(valor: object) -> object:
    """Codifica tupla em marcador JSON preservando ordem."""
    return {"$tipo": "tuple", "itens": [_encode_any(item) for item in valor]}  # type: ignore[union-attr]

def _encode_marcador_conjunto(valor: object) -> object:
    """Codifica conjunto em marcador JSON."""
    return {
        "$tipo": "conjunto",
        "itens": [_encode_any(item) for item in valor],  # type: ignore[union-attr]
    }

def _encode_marcador_lista(valor: object) -> object:
    """Codifica lista dinâmica recursivamente."""
    return [_encode_any(item) for item in valor]  # type: ignore[union-attr]

def _encode_marcador_dataclass(valor: object) -> object:
    """Codifica dataclass dinâmico recursivamente."""
    return {
        chave: _encode_any(getattr(valor, chave))
        for chave in _nomes_campos(type(valor))
    }

_CODIFICADORES_ANY = (
    (Decimal, _encode_marcador_decimal),
    (datetime, _encode_marcador_datetime),
    (date, _encode_marcador_date),
    (Enum, _encode_marcador_enum),
    (Mapping, _encode_marcador_mapping),
    (tuple, _encode_marcador_tuple),
    (set, _encode_marcador_conjunto),
    (frozenset, _encode_marcador_conjunto),
    (list, _encode_marcador_lista),
)


def _encode_any(valor: object) -> object:
    """Codifica valores de tipo dinâmico preservando tipos especiais."""
    for tipo, codificador in _CODIFICADORES_ANY:
        if isinstance(valor, tipo):
            return codificador(valor)
    if is_dataclass(valor):
        return _encode_marcador_dataclass(valor)
    return valor

def _encode_any(valor: object) -> object:
    """Codifica valores de tipo dinâmico preservando tipos especiais."""
    for tipo, codificador in _CODIFICADORES_ANY:
        if isinstance(valor, tipo):
            return codificador(valor)
    if is_dataclass(valor):
        return _encode_marcador_dataclass(valor)
    return valor

def _decodificar_marcador_tupla(valor: Mapping[str, object]) -> object:
    """Decodifica marcador de tupla."""
    return tuple(_decode_any(item) for item in valor["itens"])  # type: ignore[union-attr]

def _decodificar_marcador_conjunto(valor: Mapping[str, object]) -> object:
    """Decodifica marcador de conjunto como tupla ordenada."""
    return tuple(_decode_any(item) for item in valor["itens"])  # type: ignore[union-attr]

def _decodificar_marcador_enum(valor: Mapping[str, object]) -> object:
    """Decodifica marcador de Enum dinamicamente."""
    return _enum_dinamico(str(valor["classe"]), valor["valor"])

_DECODIFICADORES_ANY = {
    "decimal": lambda valor: Decimal(str(valor["valor"])),
    "date": lambda valor: date.fromisoformat(str(valor["valor"])),
    "datetime": lambda valor: datetime.fromisoformat(str(valor["valor"])),
    "enum": _decodificar_marcador_enum,
    "tuple": _decodificar_marcador_tupla,
    "conjunto": _decodificar_marcador_conjunto,
}


def _decode_any(valor: object) -> object:
    """Reconstrói valores dinâmicos marcados por ``_encode_any``."""
    if isinstance(valor, list):
        return [_decode_any(item) for item in valor]
    if not isinstance(valor, dict):
        return valor
    decodificador = _DECODIFICADORES_ANY.get(str(valor.get("$tipo")))
    if decodificador is not None:
        return decodificador(valor)
    return {chave: _decode_any(item) for chave, item in valor.items()}

def _decode_any(valor: object) -> object:
    """Reconstrói valores dinâmicos marcados por ``_encode_any``."""
    if isinstance(valor, list):
        return [_decode_any(item) for item in valor]
    if not isinstance(valor, dict):
        return valor
    decodificador = _DECODIFICADORES_ANY.get(str(valor.get("$tipo")))
    if decodificador is not None:
        return decodificador(valor)
    return {chave: _decode_any(item) for chave, item in valor.items()}

def _enum_dinamico(caminho: str, valor: object) -> object:
    """Importa uma classe Enum pelo caminho e instancia pelo valor."""
    import importlib

    modulo_nome, _, nome = caminho.rpartition(".")
    modulo = importlib.import_module(modulo_nome)
    classe = getattr(modulo, nome)
    return classe(valor)

def _nomes_campos(classe: type) -> tuple[str, ...]:
    """Retorna os nomes dos campos de um dataclass na ordem declarada."""
    return tuple(campo.name for campo in fields(classe))
