"""Leitor do índice legado de metadados de notícias."""
from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.persistence.documents_import_files import (
    _arquivo_invalido,
    _caminho_seguro,
    _ler_json,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord


def _carregar_indice_noticias(
    cache_root: Path, path: Path
) -> list[ImportRecord]:
    """Carrega o índice de metadados e marcadores das notícias."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "índice de notícias não é objeto")]
    itens = dados.get("itens")
    registros = _registros_itens_noticias(itens)
    registros.extend(_registros_marcadores_noticias(dados))
    return registros


def _registros_itens_noticias(itens: object) -> list[ImportRecord]:
    """Monta os registros a partir do mapa de itens do índice."""
    if not isinstance(itens, dict):
        return []
    return [
        _registro_item_noticia(relativo, meta)
        for relativo, meta in itens.items()
    ]


def _registro_item_noticia(relativo: object, meta: object) -> ImportRecord:
    """Monta o registro de um item de índice ou o reporte como inconsistente."""
    chave = _caminho_seguro(relativo)
    if chave is None or not isinstance(meta, dict):
        return ImportRecord(
            natural_key=str(relativo),
            payload={},
            errors=("item de índice de notícia inválido",),
        )
    url = meta.get("url")
    return ImportRecord(
        natural_key=chave,
        payload={
            "tipo_registro": "noticia",
            "relativo": chave,
            "secao": str(meta.get("secao") or ""),
            "titulo": str(meta.get("titulo") or ""),
            "data_publicacao": str(meta.get("data_publicacao") or ""),
            "categoria": str(meta.get("categoria") or ""),
            "url": url if isinstance(url, str) else None,
        },
    )


def _registros_marcadores_noticias(dados: dict) -> list[ImportRecord]:
    """Monta os registros dos marcadores da carga incremental da Geral."""
    registros: list[ImportRecord] = []
    for marcador in ("geral_mais_antiga", "geral_referencia"):
        valor = dados.get(marcador)
        if isinstance(valor, str) and valor:
            registros.append(
                ImportRecord(
                    natural_key=f"marcador|{marcador}",
                    payload={
                        "tipo_registro": "marcador",
                        "marcador": marcador,
                        "valor": valor,
                    },
                )
            )
    return registros
