"""Importador legado do calendário de feriados por ano."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from flowscope.application.calendar.ports import YearHolidays
from flowscope.domain.persistence import DOMINIO_CALENDARIO
from flowscope.infrastructure.calendar.storage import decode_year
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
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

DATASET_CALENDARIO = "calendario"
_TIPO_DADOS = "calendario_ano"


def _ano_do_caminho(path: Path) -> int | None:
    """Extrai o ano numérico do nome do arquivo."""
    try:
        ano = int(path.stem)
    except (TypeError, ValueError):
        return None
    return ano if ano > 0 else None


def registros_calendario(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo de ano legado em registro do framework."""
    relativo = _relativo(paths, path)
    ano = _ano_do_caminho(path)
    if ano is None:
        return [
            ImportRecord(
                relativo,
                {"path": relativo},
                errors=("nome de arquivo de ano inválido",),
            )
        ]
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            ImportRecord(
                str(ano),
                {"path": relativo},
                errors=(f"arquivo ilegível: {exc}",),
            )
        ]
    decoded = decode_year(dados, ano)
    if decoded is None:
        return [
            ImportRecord(
                str(ano),
                {"path": relativo},
                errors=("ano do calendário inválido ou schema divergente",),
            )
        ]
    return [
        ImportRecord(
            str(ano),
            {
                "path": relativo,
                "ano": ano,
                "conteudo": dados,
                "ano_decodificado": _serializar_ano(decoded),
            },
        )
    ]


def _serializar_ano(data: YearHolidays) -> dict[str, object]:
    """Serializa o ano decodificado para preservar o hash de conteúdo."""
    return {
        "year": data.year,
        "source": data.source,
        "source_url": data.source_url,
        "fetched_at": data.fetched_at,
        "ttl_seconds": data.ttl_seconds,
        "published": data.published,
        "holidays": [
            {
                "date": holiday.date.isoformat(),
                "name": holiday.name,
                "source": holiday.source,
            }
            for holiday in data.holidays
        ],
    }


class _CalendarioWriter:
    """Escritor do calendário na transação do lote do framework."""

    def __init__(
        self: _CalendarioWriter, repo: CalendarSQLiteRepository
    ) -> None:
        """Recebe o repositório SQLite do calendário."""
        self._repo = repo

    def upsert(
        self: _CalendarioWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava o ano preservando proveniência, TTL e flag de publicação."""
        ano = int(record.payload["ano"])
        dados = record.payload["conteudo"]
        decoded = decode_year(dados, ano)
        if decoded is None:
            raise ValueError(f"ano {ano} inválido no calendário legado")
        self._repo.gravar_registro_em(
            connection, decoded, ttl=decoded.ttl_seconds
        )
        return "inserted"


class CalendarLegacyImporter:
    """Orquestra a importação dos arquivos de ano do calendário."""

    def __init__(
        self: CalendarLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: CalendarSQLiteRepository | None = None,
        *,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório e versão."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or CalendarSQLiteRepository(manager, paths)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root) / "calendar" / "holidays"

    def importar(
        self: CalendarLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportRunReport]:
        """Importa os arquivos legados presentes e devolve os relatórios."""
        files = sorted(self._root.glob("*.json")) if self._root.is_dir() else []
        if not files:
            return []
        source = _ArquivosLegadoSource(
            files,
            lambda path: registros_calendario(self._paths, path),
        )
        return [
            self._framework.execute(
                domain=DOMINIO_CALENDARIO,
                dataset=DATASET_CALENDARIO,
                source_name="calendar/holidays/*.json",
                data_type=_TIPO_DADOS,
                source=source,
                writer=_CalendarioWriter(self._repo),
                batch_size=max(batch_size, 1),
            )
        ]


def importar_calendario_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportRunReport]:
    """Atalho funcional para importar o calendário legado."""
    return CalendarLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET_CALENDARIO",
    "CalendarLegacyImporter",
    "importar_calendario_legado",
    "registros_calendario",
]
