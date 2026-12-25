"""Leitores de registros legados de hashes e URLs por escopo."""
from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.persistence.documents_import_files import (
    _arquivo_invalido,
    _caminho_seguro,
    _ler_json,
)
from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    escopo_documentos,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord


def _escopo_arquivo_hash(path: Path) -> str:
    """Deriva o escopo do arquivo de hashes (ticker ou notícias)."""
    if path.parent.name == "noticias":
        return ESCOPO_NOTICIAS
    return escopo_documentos(path.stem)


def _carregar_hashes(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega um arquivo de registro hash -> caminho."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "registro de hashes não é objeto")]
    escopo = _escopo_arquivo_hash(path)
    hashes = dados.get("hashes")
    if not isinstance(hashes, dict):
        return []
    registros: list[ImportRecord] = []
    for digest, relativo in hashes.items():
        chave = _caminho_seguro(relativo)
        if not isinstance(digest, str) or not digest or chave is None:
            registros.append(
                ImportRecord(
                    natural_key=f"{escopo}|{digest}",
                    payload={},
                    errors=("entrada de hash inválida",),
                )
            )
            continue
        registros.append(
            ImportRecord(
                natural_key=f"{escopo}|{digest}",
                payload={
                    "tipo_registro": "hash",
                    "escopo": escopo,
                    "hash": digest,
                    "relativo": chave,
                },
            )
        )
    return registros


def _escopo_arquivo_url(path: Path) -> str:
    """Deriva o escopo do arquivo de URLs (ticker ou notícias)."""
    if path.parent.name == "noticias":
        return ESCOPO_NOTICIAS
    return escopo_documentos(path.stem)


def _carregar_urls(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega um arquivo de registro URL -> caminho."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "registro de URLs não é objeto")]
    escopo = _escopo_arquivo_url(path)
    urls = dados.get("urls")
    if not isinstance(urls, dict):
        return []
    registros: list[ImportRecord] = []
    for url, relativo in urls.items():
        chave = _caminho_seguro(relativo)
        if not isinstance(url, str) or chave is None:
            registros.append(
                ImportRecord(
                    natural_key=f"{escopo}|{url}",
                    payload={},
                    errors=("entrada de URL inválida",),
                )
            )
            continue
        registros.append(
            ImportRecord(
                natural_key=f"{escopo}|{url}",
                payload={
                    "tipo_registro": "url",
                    "escopo": escopo,
                    "url": url,
                    "relativo": chave,
                },
            )
        )
    return registros


