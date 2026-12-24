"""Leitores de arquivos JSON legados de resumos, textos e índice de notícias."""
from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path

from flowscope.infrastructure.persistence.documents_repository_utils import (
    validar_caminho_relativo,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportBatch,
    ImportRecord,
)


def _ler_json(path: Path) -> tuple[object | None, str | None]:
    """Lê JSON tolerando ausência/corrupção e devolve o erro legível."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return None, f"json inválido: {exc}"


def _caminho_seguro(chave: object) -> str | None:
    """Valida uma chave relativa candidata, retornando ``None`` se inválida."""
    if not isinstance(chave, str):
        return None
    try:
        return validar_caminho_relativo(chave)
    except PersistenceValidationError:
        return None


class _JsonFilesSource:
    """Fonte genérica de arquivos JSON em lotes com checkpoint por arquivo."""

    def __init__(
        self: _JsonFilesSource,
        arquivos: list[Path],
        carregar: Callable[[Path], list[ImportRecord]],
    ) -> None:
        """Recebe os arquivos ordenados e o carregador de cada arquivo."""
        self._arquivos = arquivos
        self._carregar = carregar

    def batches(
        self: _JsonFilesSource, *, checkpoint: str | None, batch_size: int
    ) -> Iterator[ImportBatch]:
        """Itera lotes de arquivos a partir do checkpoint informado."""
        inicio = 0
        if checkpoint is not None:
            for indice, arquivo in enumerate(self._arquivos):
                if arquivo.name == checkpoint:
                    inicio = indice + 1
                    break
        for posicao in range(inicio, len(self._arquivos), batch_size):
            lote = self._arquivos[posicao : posicao + batch_size]
            registros: list[ImportRecord] = []
            ultimo: str | None = None
            for arquivo in lote:
                registros.extend(self._carregar(arquivo))
                ultimo = arquivo.name
            yield ImportBatch(records=registros, checkpoint=ultimo)


def _arquivo_invalido(path: Path, erro: str) -> ImportRecord:
    """Monta registro inconsistente para um arquivo ilegível."""
    return ImportRecord(
        natural_key=path.name,
        payload={},
        errors=(erro,),
    )


def _carregar_resumos(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega resumos de um arquivo por ticker."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "documento JSON não é objeto")]
    ticker = _ticker_do_arquivo(path.stem, agrupar_noticias=True)
    resumos = dados.get("resumos")
    if not isinstance(resumos, dict):
        return []
    return [
        _registro_resumo(ticker, chave, valor)
        for chave, valor in resumos.items()
    ]


def _ticker_do_arquivo(stem: str, *, agrupar_noticias: bool) -> str:
    """Deriva o ticker do arquivo, agrupando shards de notícias."""
    if agrupar_noticias and (
        stem == "NOTICIAS" or stem.startswith("NOTICIAS-")
    ):
        return "NOTICIAS"
    return stem.upper()


def _registro_resumo(ticker: str, chave: object, valor: object) -> ImportRecord:
    """Monta o registro de resumo ou o reporte como inconsistente."""
    chave_segura = _caminho_seguro(chave)
    if chave_segura is None or not isinstance(valor, dict):
        return ImportRecord(
            natural_key=f"{ticker}|{chave}",
            payload={},
            errors=("registro de resumo inválido",),
        )
    curto = valor.get("short_summary")
    longo = valor.get("long_summary")
    return ImportRecord(
        natural_key=f"{ticker}|{chave_segura}",
        payload={
            "tipo_registro": "resumo",
            "ticker": ticker,
            "chave": chave_segura,
            "short_summary": curto if isinstance(curto, str) else "",
            "long_summary": longo if isinstance(longo, str) else "",
        },
    )


def _carregar_textos(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega textos de um arquivo por ticker/shard de notícias."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "documento JSON não é objeto")]
    escopo_arquivo = path.stem
    ticker = (
        "NOTICIAS"
        if escopo_arquivo == "NOTICIAS" or escopo_arquivo.startswith("NOTICIAS-")
        else escopo_arquivo.upper()
    )
    textos = dados.get("textos")
    if not isinstance(textos, dict):
        return []
    registros: list[ImportRecord] = []
    for chave, valor in textos.items():
        chave_segura = _caminho_seguro(chave)
        if chave_segura is None or not isinstance(valor, str):
            registros.append(
                ImportRecord(
                    natural_key=f"{escopo_arquivo}|{chave}",
                    payload={},
                    errors=("registro de texto inválido",),
                )
            )
            continue
        registros.append(
            ImportRecord(
                natural_key=f"{ticker}|{chave_segura}",
                payload={
                    "tipo_registro": "texto",
                    "ticker": ticker,
                    "chave": chave_segura,
                    "texto": valor,
                },
            )
        )
    return registros
