"""Configuração e utilitários do housekeeping com TTL."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.persistence.paths import DataPaths

TTL_PADRAO_DIAS = 30
TTL_MINIMO_DIAS = 1
JANELA_PADRAO_HORAS = 24
JANELA_MINIMA_HORAS = 1

RETENCAO_BACKUP_QUANTIDADE_PADRAO = 10
RETENCAO_BACKUP_QUANTIDADE_MINIMA = 1
RETENCAO_OPERACIONAL_DIAS_PADRAO = 30
RETENCAO_OPERACIONAL_DIAS_MINIMA = 1
INTERVALO_INTEGRIDADE_HORAS_PADRAO = 168
INTERVALO_INTEGRIDADE_HORAS_MINIMO = 1
INTERVALO_OPTIMIZE_HORAS_PADRAO = 24
INTERVALO_OPTIMIZE_HORAS_MINIMO = 1
WAL_AUTOCHECKPOINT_PAGINAS_PADRAO = 1000
WAL_AUTOCHECKPOINT_PAGINAS_MINIMO = 1
JOURNAL_SIZE_LIMIT_BYTES_PADRAO = 64 * 1024 * 1024
JOURNAL_SIZE_LIMIT_BYTES_MINIMO = 4096


@dataclass(frozen=True)
class PersistenceConfig:
    """Parâmetros validados do bloco ``persistence`` de ``config.json``."""

    raw_ttl_days: int = TTL_PADRAO_DIAS
    housekeeping_interval_hours: int = JANELA_PADRAO_HORAS
    backup_retention_count: int = RETENCAO_BACKUP_QUANTIDADE_PADRAO
    backup_retention_days: int | None = None
    operational_retention_days: int = RETENCAO_OPERACIONAL_DIAS_PADRAO
    integrity_interval_hours: int = INTERVALO_INTEGRIDADE_HORAS_PADRAO
    optimize_interval_hours: int = INTERVALO_OPTIMIZE_HORAS_PADRAO
    wal_autocheckpoint: int = WAL_AUTOCHECKPOINT_PAGINAS_PADRAO
    journal_size_limit: int = JOURNAL_SIZE_LIMIT_BYTES_PADRAO


def ler_config_persistence(paths: DataPaths) -> tuple[int, int]:
    """Lê TTL em dias e janela em horas de ``config.json`` com mínimos."""
    configuracao = ler_configuracao_persistence(paths)
    return configuracao.raw_ttl_days, configuracao.housekeeping_interval_hours


def ler_configuracao_persistence(paths: DataPaths) -> PersistenceConfig:
    """Lê o bloco ``persistence`` aplicando padrões e mínimos seguros."""
    caminho = Path(paths.config_path)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        dados = {}
    bloco = dados.get("persistence") if isinstance(dados, dict) else None
    if not isinstance(bloco, Mapping):
        return PersistenceConfig()
    dias_opcionais = _inteiro_minimo_opcional(
        bloco.get("backup_retention_days"), RETENCAO_OPERACIONAL_DIAS_MINIMA
    )
    return PersistenceConfig(
        raw_ttl_days=_inteiro_minimo(
            bloco.get("raw_ttl_days"), TTL_PADRAO_DIAS, TTL_MINIMO_DIAS
        ),
        housekeeping_interval_hours=_inteiro_minimo(
            bloco.get("housekeeping_interval_hours"),
            JANELA_PADRAO_HORAS,
            JANELA_MINIMA_HORAS,
        ),
        backup_retention_count=_inteiro_minimo(
            bloco.get("backup_retention_count"),
            RETENCAO_BACKUP_QUANTIDADE_PADRAO,
            RETENCAO_BACKUP_QUANTIDADE_MINIMA,
        ),
        backup_retention_days=dias_opcionais,
        operational_retention_days=_inteiro_minimo(
            bloco.get("operational_retention_days"),
            RETENCAO_OPERACIONAL_DIAS_PADRAO,
            RETENCAO_OPERACIONAL_DIAS_MINIMA,
        ),
        integrity_interval_hours=_inteiro_minimo(
            bloco.get("integrity_interval_hours"),
            INTERVALO_INTEGRIDADE_HORAS_PADRAO,
            INTERVALO_INTEGRIDADE_HORAS_MINIMO,
        ),
        optimize_interval_hours=_inteiro_minimo(
            bloco.get("optimize_interval_hours"),
            INTERVALO_OPTIMIZE_HORAS_PADRAO,
            INTERVALO_OPTIMIZE_HORAS_MINIMO,
        ),
        wal_autocheckpoint=_inteiro_minimo(
            bloco.get("wal_autocheckpoint"),
            WAL_AUTOCHECKPOINT_PAGINAS_PADRAO,
            WAL_AUTOCHECKPOINT_PAGINAS_MINIMO,
        ),
        journal_size_limit=_inteiro_minimo(
            bloco.get("journal_size_limit"),
            JOURNAL_SIZE_LIMIT_BYTES_PADRAO,
            JOURNAL_SIZE_LIMIT_BYTES_MINIMO,
        ),
    )


def _inteiro_minimo(valor: object, padrao: int, minimo: int) -> int:
    """Retorna inteiro respeitando o mínimo seguro."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return padrao
    return max(int(valor), minimo)


def _inteiro_minimo_opcional(valor: object, minimo: int) -> int | None:
    """Retorna inteiro do parâmetro opcional, ou ``None`` se ausente/inválido."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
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
    "INTERVALO_INTEGRIDADE_HORAS_MINIMO",
    "INTERVALO_INTEGRIDADE_HORAS_PADRAO",
    "INTERVALO_OPTIMIZE_HORAS_MINIMO",
    "INTERVALO_OPTIMIZE_HORAS_PADRAO",
    "JANELA_MINIMA_HORAS",
    "JANELA_PADRAO_HORAS",
    "JOURNAL_SIZE_LIMIT_BYTES_MINIMO",
    "JOURNAL_SIZE_LIMIT_BYTES_PADRAO",
    "RETENCAO_BACKUP_QUANTIDADE_MINIMA",
    "RETENCAO_BACKUP_QUANTIDADE_PADRAO",
    "RETENCAO_OPERACIONAL_DIAS_MINIMA",
    "RETENCAO_OPERACIONAL_DIAS_PADRAO",
    "TTL_MINIMO_DIAS",
    "TTL_PADRAO_DIAS",
    "WAL_AUTOCHECKPOINT_PAGINAS_MINIMO",
    "WAL_AUTOCHECKPOINT_PAGINAS_PADRAO",
    "PersistenceConfig",
    "agora",
    "ler_config_persistence",
    "ler_configuracao_persistence",
    "parse_dt",
    "sha256",
]
