"""Cache local da série histórica diária dos índices da B3.

Mantém o comportamento de reutilizar a série válida, preservar a última série
obsoleta quando a atualização remota falha e não gravar resultado vazio sobre
um cache válido. O TTL é de 1 dia para o ano corrente e imutável para anos
anteriores.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from flowscope.domain.index_history import IndexClose
from flowscope.infrastructure.b3.parser import INDEX_HISTORY_SCHEMA_VERSION

logger = logging.getLogger("flowscope")


@dataclass(frozen=True)
class EstadoSerieCache:
    """Estado da consulta ao cache local de uma série anual."""

    valido: bool
    fechamentos: list[IndexClose] | None = None


def consultar_serie_cache(
    cache: object,
    key: str,
    index: str,
    year: int,
    ttl_dias: int,
) -> EstadoSerieCache:
    """Consulta o cache e devolve a série fresca válida quando aplicável."""
    anterior = cache.read_meta(key)  # type: ignore[attr-defined]
    valido = _cache_serie_valida(anterior, index, year)
    if valido and _cache_serie_fresca(anterior, ttl_dias):
        fechamentos = closes_from_values(_valores_cache(anterior))
        if fechamentos or year < date.today().year:
            return EstadoSerieCache(valido=True, fechamentos=fechamentos)
    return EstadoSerieCache(valido=valido, fechamentos=None)


def serie_obsoleta_do_cache(
    cache: object, key: str, index: str, year: int
) -> list[IndexClose]:
    """Recupera a série válida armazenada, mesmo fora do TTL."""
    anterior = cache.read_meta(key)  # type: ignore[attr-defined]
    if not _cache_serie_valida(anterior, index, year):
        return []
    return closes_from_values(_valores_cache(anterior))


def gravar_serie_cache(
    cache: object,
    key: str,
    index: str,
    year: int,
    fechamentos: list[IndexClose],
    cache_valido: bool,
) -> None:
    """Grava a série quando há dados ou quando não há cache válido."""
    if not fechamentos and cache_valido:
        return
    cache.write_meta(  # type: ignore[attr-defined]
        key,
        {
            "cached_at": datetime.now(UTC).isoformat(),
            "schema_version": INDEX_HISTORY_SCHEMA_VERSION,
            "index": index,
            "year": year,
            "values": [
                [c.date.isoformat(), str(c.close)] for c in fechamentos
            ],
        },
    )


def closes_from_values(values: object) -> list[IndexClose]:
    """Reconstrói a série a partir do payload em cache tolerando inválidos."""
    if not isinstance(values, list):
        return []
    fechamentos: list[IndexClose] = []
    for item in values:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        try:
            momento = date.fromisoformat(str(item[0]))
            fechamento = IndexClose(date=momento, close=Decimal(str(item[1])))
        except (TypeError, ValueError, InvalidOperation):
            continue
        fechamentos.append(fechamento)
    return fechamentos


def _valores_cache(meta: Mapping[str, object] | None) -> object:
    """Extrai a lista de valores do metadado de cache, se presente."""
    return meta.get("values") if isinstance(meta, Mapping) else None


def _cache_serie_valida(
    meta: Mapping[str, object] | None, index: str, year: int
) -> bool:
    """Indica se o metadado de série tem schema, identidade e valores válidos."""
    if not isinstance(meta, Mapping):
        return False
    if meta.get("schema_version") != INDEX_HISTORY_SCHEMA_VERSION:
        return False
    if (
        "index" in meta
        and str(meta.get("index", "")).upper() != index.upper()
    ):
        return False
    if "year" in meta and str(meta.get("year")) != str(year):
        return False
    return isinstance(meta.get("values"), list)


def _cache_serie_fresca(
    meta: Mapping[str, object] | None, ttl_days: int
) -> bool:
    """Indica se o instante do metadado de série está dentro do TTL."""
    if not isinstance(meta, Mapping):
        return False
    bruto = meta.get("cached_at")
    if not isinstance(bruto, str):
        return False
    try:
        momento = datetime.fromisoformat(bruto)
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return (datetime.now(UTC) - momento).days < ttl_days


__all__ = [
    "EstadoSerieCache",
    "closes_from_values",
    "consultar_serie_cache",
    "gravar_serie_cache",
    "serie_obsoleta_do_cache",
]
