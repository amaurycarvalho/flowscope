"""Codec canônico de snapshots analíticos endereçados por hash.

O hash SHA-256 é calculado sobre a serialização canônica do envelope
``(tipo, schema_version, payload)``. Decimais usam o texto canônico do
componente central e valores ``float`` são rejeitados explicitamente.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from flowscope.application.analytics_ports import SnapshotAnalitico
from flowscope.infrastructure.persistence.decimals import (
    canonical_text,
    parse_text,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)


def _codificar_valor_snapshot(valor: object) -> object:
    """Codifica valor de snapshot preservando tipos e rejeitando float."""
    if valor is None or isinstance(valor, (bool, str, int)):
        return valor
    if isinstance(valor, float):
        raise PersistenceDecimalError(
            "Valor float não é permitido em snapshot analítico"
        )
    if isinstance(valor, Decimal):
        return {"$tipo": "decimal", "valor": canonical_text(valor)}
    if isinstance(valor, datetime):
        return {"$tipo": "datetime", "valor": valor.isoformat()}
    if isinstance(valor, date):
        return {"$tipo": "date", "valor": valor.isoformat()}
    if isinstance(valor, Enum):
        return {"$tipo": "enum", "valor": valor.value}
    return _codificar_composto_snapshot(valor)


def _codificar_composto_snapshot(valor: object) -> object:
    """Codifica mapeamentos, coleções e demais valores do snapshot."""
    if isinstance(valor, Mapping):
        return {
            str(chave): _codificar_valor_snapshot(valor[chave])
            for chave in sorted(valor, key=str)
        }
    if isinstance(valor, (list, tuple, set, frozenset)):
        itens = [_codificar_valor_snapshot(item) for item in valor]
        if isinstance(valor, (set, frozenset)):
            itens.sort(key=lambda item: json.dumps(item, sort_keys=True))
        return itens
    return str(valor)


def _decodificar_valor_snapshot(valor: object) -> object:
    """Decodifica valor de snapshot a partir dos marcadores canônicos."""
    if isinstance(valor, list):
        return [_decodificar_valor_snapshot(item) for item in valor]
    if not isinstance(valor, Mapping):
        return valor
    tipo = valor.get("$tipo")
    if tipo == "decimal":
        return parse_text(str(valor.get("valor", "")))
    if tipo == "datetime":
        return datetime.fromisoformat(str(valor.get("valor", "")))
    if tipo == "date":
        return date.fromisoformat(str(valor.get("valor", "")))
    if tipo == "enum":
        return valor.get("valor")
    return {
        chave: _decodificar_valor_snapshot(item)
        for chave, item in valor.items()
    }


def _snapshot_para_json(
    tipo: str, schema_version: str, payload: Mapping[str, object]
) -> str:
    """Serializa envelope canônico usado como entrada do hash do snapshot."""
    envelope = {
        "tipo": tipo,
        "schema_version": schema_version,
        "payload": _codificar_valor_snapshot(payload),
    }
    return json.dumps(
        envelope,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def hash_snapshot(
    tipo: str, schema_version: str, payload: Mapping[str, object]
) -> str:
    """Calcula o hash SHA-256 canônico de um snapshot analítico."""
    return hashlib.sha256(
        _snapshot_para_json(tipo, schema_version, payload).encode("utf-8")
    ).hexdigest()


def payload_snapshot_json(payload: Mapping[str, object]) -> str:
    """Serializa somente o payload do snapshot de forma determinística."""
    return json.dumps(
        _codificar_valor_snapshot(payload),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def snapshot_de_payload(
    payload_json: str,
    *,
    tipo: str,
    schema_version: str,
    hash_snapshot: str = "",
    criado_em: datetime | None = None,
) -> SnapshotAnalitico:
    """Reconstrói o snapshot a partir do payload JSON persistido."""
    try:
        dados = json.loads(payload_json)
    except (TypeError, json.JSONDecodeError) as exc:
        raise PersistenceValidationError(
            f"Payload de snapshot inválido: {exc}"
        ) from exc
    if not isinstance(dados, Mapping):
        raise PersistenceValidationError(
            "Payload de snapshot não é objeto JSON"
        )
    decodificado = _decodificar_valor_snapshot(dados)
    if not isinstance(decodificado, Mapping):
        raise PersistenceValidationError("Snapshot decodificado inválido")
    return SnapshotAnalitico(
        tipo=tipo,
        schema_version=schema_version,
        payload=decodificado,
        criado_em=criado_em,
        hash=hash_snapshot,
    )


def snapshot_com_hash(snapshot: SnapshotAnalitico) -> SnapshotAnalitico:
    """Retorna uma cópia do snapshot com hash calculado se ainda ausente."""
    if snapshot.hash:
        return snapshot
    return SnapshotAnalitico(
        tipo=snapshot.tipo,
        schema_version=snapshot.schema_version,
        payload=snapshot.payload,
        criado_em=snapshot.criado_em,
        hash=hash_snapshot(
            snapshot.tipo, snapshot.schema_version, snapshot.payload
        ),
    )


__all__ = [
    "hash_snapshot",
    "payload_snapshot_json",
    "snapshot_com_hash",
    "snapshot_de_payload",
]
