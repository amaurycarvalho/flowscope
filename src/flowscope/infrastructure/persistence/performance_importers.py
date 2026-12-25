"""Importadores legados do snapshot e do cache de Performance.

Lê ``performance/latest.json`` e ``performance/<sha256>.json`` somente para
leitura, preservando contexto, chaves, benchmarks, tickers, valores e flags,
usando o framework de importação (lotes, checkpoint, retomada e idempotência).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from flowscope.application.performance.modelos import (
    PerformanceCacheKey,
    benchmark_de_dict,
)
from flowscope.application.performance.snapshot import snapshot_de_dict
from flowscope.domain.persistence import DOMINIO_PERFORMANCE
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.import_control import ImportRunReport
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.market_importer_common import _relativo
from flowscope.infrastructure.persistence.market_importer_sources import (
    _ArquivosLegadoSource,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.performance_codecs import (
    PerformanceCodec,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)

DATASET_SNAPSHOT = "performance_snapshot"
DATASET_CACHE = "performance_cache"
_TIPO_SNAPSHOT = "snapshot_performance"
_TIPO_CACHE = "cache_performance"


def chave_de_string(valor: object) -> PerformanceCacheKey | None:
    """Reconstrói a chave lógica versionada a partir da identidade textual."""
    if not isinstance(valor, str):
        return None
    partes = valor.split("|")
    if len(partes) != 7:
        return None
    try:
        schema_version = int(partes[0])
        period_days = int(partes[3])
        ref_date = date.fromisoformat(partes[2])
    except ValueError:
        return None
    if schema_version <= 0 or period_days <= 0 or not partes[1]:
        return None
    return PerformanceCacheKey(
        schema_version=schema_version,
        index=partes[1],
        ref_date=ref_date,
        period_days=period_days,
        sampling_method=partes[4],
        tickers=tuple(t for t in partes[5].split(",") if t),
        return_basis=partes[6],
    )


def registros_snapshot(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Interpreta o arquivo de snapshot em um registro do framework."""
    relativo = _relativo(paths, path)
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=(f"arquivo ilegível: {exc}",),
            )
        ]
    if snapshot_de_dict(dados) is None:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("snapshot inválido ou de schema divergente",),
            )
        ]
    return [
        ImportRecord(
            relativo,
            {"path": relativo, "snapshot": dados},
        )
    ]


def registros_cache(paths: DataPaths, path: Path) -> Sequence[ImportRecord]:
    """Interpreta um arquivo de cache de Performance em um registro."""
    relativo = _relativo(paths, path)
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=(f"arquivo ilegível: {exc}",),
            )
        ]
    if not isinstance(dados, dict):
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("cache não é objeto JSON",),
            )
        ]
    chave = chave_de_string(dados.get("chave"))
    if chave is None:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("chave lógica inválida",),
            )
        ]
    if dados.get("schema_version") != chave.schema_version:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("schema_version divergente da chave",),
            )
        ]
    resultado = dados.get("resultado")
    if benchmark_de_dict(resultado) is None:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("resultado do cache inválido",),
            )
        ]
    return [
        ImportRecord(
            chave.identidade(),
            {"path": relativo, "chave": chave.identidade(), "conteudo": dados},
        )
    ]


class _PerformanceWriter:
    """Escritor de Performance na transação do lote do framework."""

    def __init__(
        self: _PerformanceWriter,
        repo: PerformanceRepository,
        *,
        tipo: str,
        codec: PerformanceCodec | None = None,
    ) -> None:
        """Recebe o repositório, o tipo de registro e o codec."""
        self._repo = repo
        self._tipo = tipo
        self._codec = codec or repo.codec

    def upsert(self: _PerformanceWriter, connection: object, record: ImportRecord) -> str:
        """Aplica o snapshot ou cache na transação recebida."""
        if self._tipo == DATASET_SNAPSHOT:
            snapshot = record.payload["snapshot"]
            self._repo.gravar_snapshot_em(connection, snapshot)  # type: ignore[arg-type]
            return "inserted"
        dados = record.payload["conteudo"]
        chave = chave_de_string(dados.get("chave"))  # type: ignore[union-attr]
        if chave is None:
            raise ValueError("chave lógica inválida no cache de Performance")
        self._repo.registrar_cache_em(  # type: ignore[arg-type]
            connection, chave, dados["resultado"]  # type: ignore[index]
        )
        return "inserted"


class PerformanceLegacyImporter:
    """Orquestra a importação legada do snapshot e dos caches."""

    def __init__(
        self: PerformanceLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: PerformanceRepository | None = None,
        *,
        codec: PerformanceCodec | None = None,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório, codec e versão."""
        self._manager = manager
        self._paths = paths
        self._codec = codec or PerformanceCodec()
        self._repo = repo or PerformanceRepository(manager, codec=self._codec)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root) / "performance"

    def importar(
        self: PerformanceLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportRunReport]:
        """Importa snapshot e arquivos de cache presentes e devolve relatórios."""
        relatorios: list[ImportRunReport] = []
        snapshot = self._root / "latest.json"
        if snapshot.exists():
            source = _ArquivosLegadoSource(
                [snapshot],
                lambda path: registros_snapshot(self._paths, path),
            )
            relatorios.append(
                self._framework.execute(
                    domain=DOMINIO_PERFORMANCE,
                    dataset=DATASET_SNAPSHOT,
                    source_name="performance/latest.json",
                    data_type=_TIPO_SNAPSHOT,
                    source=source,
                    writer=_PerformanceWriter(
                        self._repo,
                        tipo=DATASET_SNAPSHOT,
                        codec=self._codec,
                    ),
                    batch_size=max(batch_size, 1),
                )
            )
        caches = sorted(
            path
            for path in self._root.glob("*.json")
            if path.name != "latest.json"
        )
        if caches:
            source = _ArquivosLegadoSource(
                caches,
                lambda path: registros_cache(self._paths, path),
            )
            relatorios.append(
                self._framework.execute(
                    domain=DOMINIO_PERFORMANCE,
                    dataset=DATASET_CACHE,
                    source_name="performance/*.json",
                    data_type=_TIPO_CACHE,
                    source=source,
                    writer=_PerformanceWriter(
                        self._repo,
                        tipo=DATASET_CACHE,
                        codec=self._codec,
                    ),
                    batch_size=max(batch_size, 1),
                )
            )
        return relatorios


def importar_performance_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportRunReport]:
    """Atalho funcional para importar o legado de Performance."""
    return PerformanceLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET_CACHE",
    "DATASET_SNAPSHOT",
    "PerformanceLegacyImporter",
    "chave_de_string",
    "importar_performance_legado",
    "registros_cache",
    "registros_snapshot",
]
