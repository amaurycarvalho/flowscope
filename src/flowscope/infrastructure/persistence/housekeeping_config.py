"""Configuração e utilitários do housekeeping com TTL."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.persistence.paths import DataPaths

TTL_PADRAO_DIAS = 30
TTL_MINIMO_DIAS = 1
JANELA_PADRAO_HORAS = 24
JANELA_MINIMA_HORAS = 1


def ler_config_persistence(paths: DataPaths) -> tuple[int, int]:
    """Lê TTL em dias e janela em horas de ``config.json`` com mínimos."""
    caminho = Path(paths.config_path)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        dados = {}
    bloco = dados.get("persistence") if isinstance(dados, dict) else None
    if not isinstance(bloco, Mapping):
        return TTL_PADRAO_DIAS, JANELA_PADRAO_HORAS
    ttl = _inteiro_minimo(
        bloco.get("raw_ttl_days"), TTL_PADRAO_DIAS, TTL_MINIMO_DIAS
    )
    janela = _inteiro_minimo(
        bloco.get("housekeeping_interval_hours"),
        JANELA_PADRAO_HORAS,
        JANELA_MINIMA_HORAS,
    )
    return ttl, janela


def _inteiro_minimo(valor: object, padrao: int, minimo: int) -> int:
    """Retorna inteiro respeitando o mínimo seguro."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return padrao
    return max(int(valor), minimo)


def agora() -> datetime:
    """Retorna o instante UTC corrente."""
    return datetime.now(UTC)


def parse_dt(valor: object) -> datetime | None:
    """Interpreta um instante ISO tolerando fuso ausente."""
    if not isinstance(valor, str) or not valor:
        return None
    try:
        parsed = datetime.fromisoformat(valor)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def sha256(path: Path) -> str:
    """Calcula o SHA-256 do conteúdo do arquivo."""
    digest = hashlib.sha256()
    with path.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


__all__ = [
    "JANELA_MINIMA_HORAS",
    "JANELA_PADRAO_HORAS",
    "TTL_MINIMO_DIAS",
    "TTL_PADRAO_DIAS",
    "agora",
    "ler_config_persistence",
    "parse_dt",
    "sha256",
]
