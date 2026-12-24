"""Verificações de hashes e URLs na equivalência de documentos."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.documents_importers import (
    _carregar_hashes,
    _carregar_urls,
)

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )


class DocumentsEquivalenceChecksMixin:
    """Verificações de registros de hash e URL."""

    def _check_hashes(self: DocumentsRepository) -> EquivalenceCheck:
        """Compara registros de hash por escopo."""
        legado = self._mapa_hash_legado()
        banco: dict[str, dict[str, str]] = {}
        escopos = set(legado) | set(self._repo.escopos_com_hash())
        for escopo in escopos:
            banco[escopo] = self._repo.hashes(escopo)
        legado = {escopo: legado.get(escopo, {}) for escopo in escopos}
        ok = legado == banco
        detalhe = "" if ok else f"escopos legado={sorted(legado)} banco={sorted(banco)}"
        return self._check("document_hashes", ok, detalhe)

    def _mapa_hash_legado(self: DocumentsRepository) -> dict[str, dict[str, str]]:
        """Lê os registros de hash legados agrupados por escopo."""
        arquivos: list[Path] = []
        pasta = self._root / "document-hashes"
        if pasta.is_dir():
            arquivos.extend(sorted(pasta.glob("*.json")))
        noticias = self._root / "noticias" / "hashes.json"
        if noticias.is_file():
            arquivos.append(noticias)
        mapa: dict[str, dict[str, str]] = defaultdict(dict)
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_hashes(self._root, p)
        ):
            if not registro.is_valid:
                continue
            payload = registro.payload
            mapa[str(payload["escopo"])][str(payload["hash"])] = str(
                payload["relativo"]
            )
        return dict(mapa)

    def _check_urls(self: DocumentsRepository) -> EquivalenceCheck:
        """Compara registros de URL por escopo."""
        legado = self._mapa_url_legado()
        escopos = set(legado) | set(self._repo.escopos_com_url())
        banco = {
            escopo: self._repo.urls(escopo) for escopo in escopos
        }
        legado = {escopo: legado.get(escopo, {}) for escopo in escopos}
        ok = legado == banco
        detalhe = "" if ok else f"escopos legado={sorted(legado)} banco={sorted(banco)}"
        return self._check("url_downloads", ok, detalhe)

    def _mapa_url_legado(self: DocumentsRepository) -> dict[str, dict[str, str]]:
        """Lê os registros de URL legados agrupados por escopo."""
        arquivos: list[Path] = []
        pasta = self._root / "url-downloads"
        if pasta.is_dir():
            arquivos.extend(sorted(pasta.glob("*.json")))
        noticias = self._root / "noticias" / "url-downloads.json"
        if noticias.is_file():
            arquivos.append(noticias)
        mapa: dict[str, dict[str, str]] = defaultdict(dict)
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_urls(self._root, p)
        ):
            if not registro.is_valid:
                continue
            payload = registro.payload
            mapa[str(payload["escopo"])][str(payload["url"])] = str(
                payload["relativo"]
            )
        return dict(mapa)

