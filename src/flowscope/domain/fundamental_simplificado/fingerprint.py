"""Hash determinístico das entradas do perfil simplificado."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from enum import Enum


def canonicalizar_valor(valor: object) -> object:
    """Retorna tipos de domínio em estrutura JSON determinística."""
    if isinstance(valor, Decimal):
        return {"$tipo": "decimal", "valor": str(valor)}
    if isinstance(valor, datetime):
        return {"$tipo": "datetime", "valor": valor.isoformat()}
    if isinstance(valor, date):
        return {"$tipo": "date", "valor": valor.isoformat()}
    if isinstance(valor, Enum):
        return {"$tipo": "enum", "valor": valor.value}
    if isinstance(valor, Mapping):
        return {
            str(chave): canonicalizar_valor(valor[chave])
            for chave in sorted(valor, key=str)
        }
    if isinstance(valor, (list, tuple, set, frozenset)):
        itens = [canonicalizar_valor(item) for item in valor]
        if isinstance(valor, (set, frozenset)):
            itens.sort(key=lambda item: json.dumps(item, sort_keys=True))
        return itens
    return valor


def serializar_canonico(entradas: Mapping[str, object]) -> str:
    """Serializa entradas com chaves e coleções ordenadas."""
    return json.dumps(
        canonicalizar_valor(entradas),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def hash_entradas(entradas: Mapping[str, object]) -> str:
    """Calcula SHA-256 determinístico das entradas normalizadas."""
    return hashlib.sha256(
        serializar_canonico(entradas).encode("utf-8")
    ).hexdigest()


__all__ = ["canonicalizar_valor", "hash_entradas", "serializar_canonico"]
