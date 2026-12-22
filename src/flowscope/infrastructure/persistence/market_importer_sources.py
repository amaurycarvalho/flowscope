"""Fonte de lotes do framework de importação e parsers legados."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

from flowscope.infrastructure.persistence.import_framework import (
    ImportBatch,
    ImportRecord,
)
from flowscope.infrastructure.persistence.market_importer_classes_sources import (
    registro_carteira,
    registro_listagem,
    registros_classes,
    registros_codecvm,
)
from flowscope.infrastructure.persistence.market_importer_identity_sources import (
    registro_identidade,
    registros_resolucao,
)
from flowscope.infrastructure.persistence.market_importer_market_sources import (
    registro_csv,
    registro_historico,
    registro_short_interest,
)


class _ArquivosLegadoSource:
    """Itera arquivos legados ordenados com retomada por checkpoint."""

    def __init__(
        self: _ArquivosLegadoSource,
        files: Sequence[Path],
        parser: Callable[[Path], Sequence[ImportRecord]],
    ) -> None:
        """Recebe arquivos ordenados e o parser de cada arquivo."""
        self._files = tuple(sorted(files, key=lambda item: item.as_posix()))
        self._parser = parser

    def batches(
        self: _ArquivosLegadoSource, *, checkpoint: str | None, batch_size: int
    ) -> Iterator[ImportBatch]:
        """Produz lotes a partir do checkpoint, sem alterar a fonte."""
        pendentes = [
            path
            for path in self._files
            if checkpoint is None or path.as_posix() > checkpoint
        ]
        lote: list[ImportRecord] = []
        ultimo = checkpoint
        for path in pendentes:
            registros = list(self._parser(path))
            if not registros:
                continue
            lote.extend(registros)
            ultimo = path.as_posix()
            if len(lote) >= batch_size:
                yield ImportBatch(tuple(lote), ultimo)
                lote = []
        if lote:
            yield ImportBatch(tuple(lote), ultimo)


__all__ = [
    "_ArquivosLegadoSource",
    "registro_carteira",
    "registro_csv",
    "registro_historico",
    "registro_identidade",
    "registro_listagem",
    "registro_short_interest",
    "registros_classes",
    "registros_codecvm",
    "registros_resolucao",
]
