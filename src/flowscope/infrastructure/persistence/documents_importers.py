"""Importadores legados do domínio ``documentos_noticias``."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.infrastructure.persistence.documents_import_assessments import (
    _carregar_guidance,
    _carregar_inferencias,
)
from flowscope.infrastructure.persistence.documents_import_files import (
    _carregar_resumos,
    _carregar_textos,
    _JsonFilesSource,
)
from flowscope.infrastructure.persistence.documents_import_noticias import (
    _carregar_indice_noticias,
)
from flowscope.infrastructure.persistence.documents_import_urls import (
    _carregar_hashes,
    _carregar_urls,
)
from flowscope.infrastructure.persistence.documents_import_writer import (
    DocumentsImportWriter,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.import_control import ImportRunReport
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.paths import DataPaths


class DocumentsLegacyImporter:
    """Importa todos os stores legados de documentos/notícias pelo framework."""

    def __init__(
        self: DocumentsLegacyImporter,
        framework: ImportFramework,
        repo: DocumentsRepository,
        paths: DataPaths,
        *,
        cache_root: Path | None = None,
    ) -> None:
        """Recebe framework, repositório, caminhos e a raiz de cache legada."""
        self._framework = framework
        self._repo = repo
        self._paths = paths
        self._cache_root = Path(
            cache_root if cache_root is not None else paths.legacy_root
        )
        self._writer = DocumentsImportWriter(repo)

    def importar(
        self: DocumentsLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportRunReport]:
        """Executa os importadores de todos os datasets do domínio."""
        return [
            self._importar_resumos(batch_size),
            self._importar_textos(batch_size),
            self._importar_indice_noticias(batch_size),
            self._importar_hashes(batch_size),
            self._importar_urls(batch_size),
            self._importar_guidance(batch_size),
            self._importar_inferencias(batch_size),
        ]

    def _importar(
        self: DocumentsLegacyImporter,
        *,
        dataset: str,
        source_name: str,
        data_type: str,
        arquivos: list[Path],
        carregar: Callable[[Path], list[ImportRecord]],
        batch_size: int,
    ) -> ImportRunReport:
        """Executa um dataset pelo framework comum."""
        source = _JsonFilesSource(arquivos, carregar)
        return self._framework.execute(
            domain=DOMINIO_DOCUMENTOS_NOTICIAS,
            dataset=dataset,
            source_name=source_name,
            data_type=data_type,
            source=source,
            writer=self._writer,
            batch_size=batch_size,
        )

    def _importar_resumos(self: DocumentsLegacyImporter, batch_size: int) -> ImportRunReport:
        """Importa ``document-summaries``."""
        pasta = self._cache_root / "document-summaries"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        return self._importar(
            dataset="document_summaries",
            source_name="document-summaries",
            data_type="resumos",
            arquivos=arquivos,
            carregar=lambda p: _carregar_resumos(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_textos(self: DocumentsLegacyImporter, batch_size: int) -> ImportRunReport:
        """Importa ``document-texts`` (shards e ``NOTICIAS.json``)."""
        pasta = self._cache_root / "document-texts"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        return self._importar(
            dataset="document_texts",
            source_name="document-texts",
            data_type="textos",
            arquivos=arquivos,
            carregar=lambda p: _carregar_textos(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_indice_noticias(
        self: DocumentsLegacyImporter, batch_size: int
    ) -> ImportRunReport:
        """Importa ``noticias/index.json``."""
        arquivo = self._cache_root / "noticias" / "index.json"
        arquivos = [arquivo] if arquivo.is_file() else []
        return self._importar(
            dataset="noticias_index",
            source_name="noticias/index.json",
            data_type="indice_noticias",
            arquivos=arquivos,
            carregar=lambda p: _carregar_indice_noticias(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_hashes(self: DocumentsLegacyImporter, batch_size: int) -> ImportRunReport:
        """Importa ``document-hashes`` e ``noticias/hashes.json``."""
        arquivos: list[Path] = []
        pasta = self._cache_root / "document-hashes"
        if pasta.is_dir():
            arquivos.extend(sorted(pasta.glob("*.json")))
        noticias = self._cache_root / "noticias" / "hashes.json"
        if noticias.is_file():
            arquivos.append(noticias)
        return self._importar(
            dataset="document_hashes",
            source_name="document-hashes",
            data_type="hashes",
            arquivos=arquivos,
            carregar=lambda p: _carregar_hashes(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_urls(self: DocumentsLegacyImporter, batch_size: int) -> ImportRunReport:
        """Importa ``url-downloads`` e ``noticias/url-downloads.json``."""
        arquivos: list[Path] = []
        pasta = self._cache_root / "url-downloads"
        if pasta.is_dir():
            arquivos.extend(sorted(pasta.glob("*.json")))
        noticias = self._cache_root / "noticias" / "url-downloads.json"
        if noticias.is_file():
            arquivos.append(noticias)
        return self._importar(
            dataset="url_downloads",
            source_name="url-downloads",
            data_type="urls",
            arquivos=arquivos,
            carregar=lambda p: _carregar_urls(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_guidance(self: DocumentsLegacyImporter, batch_size: int) -> ImportRunReport:
        """Importa ``guidance/<TICKER>.json``."""
        pasta = self._cache_root / "guidance"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        return self._importar(
            dataset="guidance",
            source_name="guidance",
            data_type="guidance",
            arquivos=arquivos,
            carregar=lambda p: _carregar_guidance(self._cache_root, p),
            batch_size=batch_size,
        )

    def _importar_inferencias(
        self: DocumentsLegacyImporter, batch_size: int
    ) -> ImportRunReport:
        """Importa ``direitos-obrigacoes/inferencias/<TICKER>.json``."""
        pasta = (
            self._cache_root / "direitos-obrigacoes" / "inferencias"
        )
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        return self._importar(
            dataset="direitos_obrigacoes_inferencias",
            source_name="direitos-obrigacoes/inferencias",
            data_type="inferencias",
            arquivos=arquivos,
            carregar=lambda p: _carregar_inferencias(self._cache_root, p),
            batch_size=batch_size,
        )


__all__ = [
    "DocumentsImportWriter",
    "DocumentsLegacyImporter",
]
