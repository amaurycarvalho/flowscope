"""Escritor orientado ao domínio para o framework de importação."""
from __future__ import annotations

import sqlite3

from flowscope.application.renda_fixa.serializacao_inferencias import (
    carteira_inferencias_de_dict,
)
from flowscope.infrastructure.persistence.documents_codecs import (
    avaliacao_de_registro_legado,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord


class DocumentsImportWriter:
    """Escritor orientado ao domínio para o framework de importação."""

    def __init__(
        self: DocumentsImportWriter, repo: DocumentsRepository
    ) -> None:
        """Recebe o repositório canônico."""
        self._repo = repo

    def upsert(
        self: DocumentsImportWriter,
        connection: sqlite3.Connection,
        record: ImportRecord,
    ) -> str:
        """Aplica o registro na transação recebida pelo framework."""
        if not record.is_valid:
            return "ignored"
        payload = dict(record.payload)
        aplicador = _APLICADORES.get(str(payload.get("tipo_registro")))
        if aplicador is None:
            return "ignored"
        return aplicador(self, connection, payload)

    def _texto(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de texto extraído."""
        self._repo.salvar_texto_em(connection, str(payload["ticker"]), str(payload["chave"]), str(payload["texto"]))
        return "inserted"

    def _resumo(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de resumo."""
        self._repo.salvar_resumo_em(connection, str(payload["ticker"]), str(payload["chave"]), str(payload["short_summary"]), str(payload["long_summary"]))
        return "inserted"

    def _noticia(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de metadados de notícia."""
        url = payload.get("url")
        self._repo.registrar_noticia_em(connection, str(payload["relativo"]), secao=str(payload["secao"]), titulo=str(payload["titulo"]), data_publicacao=str(payload["data_publicacao"]), categoria=str(payload["categoria"]), url=url if isinstance(url, str) else None)
        return "inserted"

    def _marcador(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um marcador da carga incremental de notícias."""
        marcador = str(payload["marcador"])
        self._repo._atualizar_marcador_em(connection, marcador, str(payload["valor"]), minimo=marcador == "geral_mais_antiga")
        return "inserted"

    def _hash(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de hash canônico."""
        self._repo.registrar_hash_em(connection, str(payload["escopo"]), str(payload["hash"]), str(payload["relativo"]))
        return "inserted"

    def _url(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de URL canônica."""
        self._repo.registrar_url_em(connection, str(payload["escopo"]), str(payload["url"]), str(payload["relativo"]))
        return "inserted"

    def _guidance(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de avaliação de guidance."""
        avaliacao = avaliacao_de_registro_legado(payload["avaliacao"])
        if avaliacao is None:
            return "ignored"
        self._repo.salvar_guidance_em(connection, str(payload["ticker"]), str(payload["chave"]), avaliacao)
        return "inserted"

    def _inferencias(self: DocumentsImportWriter, connection: sqlite3.Connection, payload: dict) -> str:
        """Aplica um registro de carteira de inferências."""
        carteira = carteira_inferencias_de_dict(payload["carteira"])
        self._repo.gravar_inferencias_em(connection, carteira)
        return "inserted"


_APLICADORES = {
    "texto": DocumentsImportWriter._texto,
    "resumo": DocumentsImportWriter._resumo,
    "noticia": DocumentsImportWriter._noticia,
    "marcador": DocumentsImportWriter._marcador,
    "hash": DocumentsImportWriter._hash,
    "url": DocumentsImportWriter._url,
    "guidance": DocumentsImportWriter._guidance,
    "inferencias": DocumentsImportWriter._inferencias,
}


__all__ = ["DocumentsImportWriter"]
