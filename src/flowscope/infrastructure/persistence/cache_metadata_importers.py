"""Importador legado dos metadados de frescor dos caches condicionais."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from flowscope.domain.persistence import DOMINIO_CACHE_METADADOS
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)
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

DATASET_CACHE_METADADOS = "cache_metadados"
_TIPO_DADOS = "metadado_frescor"

#: Prefixos das chaves de metadados de frescor legadas conhecidas.
PREFIXOS_CACHE_METADADOS: tuple[str, ...] = (
    "portfolio_",
    "fundos_listados_",
    "fund_resolution_",
    "fund_classes_",
    "codecvm_",
    "fund_identity_fresh_",
    "index_history_",
    "b3_emprestimos_",
    "fundamentus_",
    "cvm_",
)


def arquivo_metadata_legado(path: Path) -> bool:
    """Indica se o arquivo pertence aos metadados de frescor conhecidos."""
    if path.suffix.lower() != ".json" or not path.is_file():
        return False
    nome = path.name
    if nome.startswith("fundamentus_") and "proventos" in nome:
        return False
    return nome.startswith(PREFIXOS_CACHE_METADADOS)


def registros_metadados(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo de metadados legado em registro do framework."""
    relativo = _relativo(paths, path)
    chave = path.stem
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            ImportRecord(
                chave,
                {"path": relativo},
                errors=(f"arquivo ilegível: {exc}",),
            )
        ]
    if not isinstance(dados, dict):
        return [
            ImportRecord(
                chave,
                {"path": relativo},
                errors=("metadado não é objeto JSON",),
            )
        ]
    return [
        ImportRecord(
            chave,
            {"path": relativo, "dados": dados},
        )
    ]


class _CacheMetadataWriter:
    """Escritor de metadados na transação do lote do framework."""

    def __init__(
        self: _CacheMetadataWriter, repo: CacheEstadoRepository
    ) -> None:
        """Recebe o repositório SQLite de metadados."""
        self._repo = repo

    def upsert(
        self: _CacheMetadataWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava o frescor na transação e mantém o payload em arquivo."""
        dados = record.payload["dados"]
        self._repo.gravar_em(connection, record.natural_key, dados)  # type: ignore[arg-type]
        return "inserted"


class CacheMetadataLegacyImporter:
    """Orquestra a importação dos metadados de frescor legados."""

    def __init__(
        self: CacheMetadataLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: CacheEstadoRepository | None = None,
        *,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or CacheEstadoRepository(
            manager, paths.cache_dir
        )
        self._framework = ImportFramework(manager, app_version=app_version)

    def importar(
        self: CacheMetadataLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportRunReport]:
        """Importa os metadados presentes na raiz do cache legado."""
        raiz = Path(self._paths.legacy_root)
        if not raiz.is_dir():
            return []
        files = sorted(
            path
            for path in raiz.glob("*.json")
            if arquivo_metadata_legado(path)
        )
        if not files:
            return []
        source = _ArquivosLegadoSource(
            files,
            lambda path: registros_metadados(self._paths, path),
        )
        return [
            self._framework.execute(
                domain=DOMINIO_CACHE_METADADOS,
                dataset=DATASET_CACHE_METADADOS,
                source_name="cache/*.json",
                data_type=_TIPO_DADOS,
                source=source,
                writer=_CacheMetadataWriter(self._repo),
                batch_size=max(batch_size, 1),
            )
        ]


def importar_cache_metadados_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportRunReport]:
    """Atalho funcional para importar metadados de frescor legados."""
    return CacheMetadataLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET_CACHE_METADADOS",
    "CacheMetadataLegacyImporter",
    "importar_cache_metadados_legado",
    "registros_metadados",
]
