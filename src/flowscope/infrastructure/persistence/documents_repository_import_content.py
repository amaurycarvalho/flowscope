"""Mixin de operações de escrita na transação de importação (conteúdo)."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

import sqlite3

from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    _ano_mes_caminho,
    _tipo_de_escopo,
    escopo_para_ticker,
    validar_caminho_relativo,
)


class DocumentsImportContentMixin:
    """Garantia de documento e gravação de texto/resumo/notícia em transação."""

    def garantir_documento_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        *,
        escopo: str,
        chave: str,
        tipo: str = "documento",
        ticker: str | None = None,
        secao: str | None = None,
        fonte: str | None = None,
        categoria: str | None = None,
        ano: int | None = None,
        mes: int | None = None,
        tipo_arquivo: str | None = None,
        url: str | None = None,
        titulo: str | None = None,
        data_publicacao: str | None = None,
        instrumento_id: int | None = None,
    ) -> int:
        """Garante o documento dentro da transação recebida."""
        return self._garantir_documento_em(
            conn,
            escopo=escopo,
            chave=chave,
            tipo=tipo,
            ticker=ticker,
            secao=secao,
            fonte=fonte,
            categoria=categoria,
            ano=ano,
            mes=mes,
            tipo_arquivo=tipo_arquivo,
            url=url,
            titulo=titulo,
            data_publicacao=data_publicacao,
            instrumento_id=instrumento_id,
        )

    def salvar_texto_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        ticker: str,
        chave: str,
        texto: str,
        *,
        hash_origem: str | None = None,
    ) -> None:
        """Grava o texto na transação recebida, sincronizando o FTS."""
        escopo = escopo_para_ticker(ticker)
        doc_id = self._garantir_documento_em(
            conn,
            escopo=escopo,
            chave=chave,
            tipo=_tipo_de_escopo(escopo),
            ticker=None if escopo == ESCOPO_NOTICIAS else ticker,
            secao=None,
            fonte=None,
            categoria=None,
            ano=None,
            mes=None,
            tipo_arquivo=None,
            url=None,
            titulo=None,
            data_publicacao=None,
            instrumento_id=None,
        )
        conn.execute(
            "INSERT INTO documento_texto "
            "(documento_id, texto, hash_origem, atualizado_em) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(documento_id) DO UPDATE SET "
            "texto = excluded.texto, hash_origem = excluded.hash_origem, "
            "atualizado_em = excluded.atualizado_em",
            (doc_id, texto, hash_origem, self._agora()),
        )
        self._sincronizar_busca_em(conn, doc_id)

    def salvar_resumo_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        ticker: str,
        chave: str,
        short_summary: str,
        long_summary: str,
    ) -> None:
        """Grava o resumo na transação recebida, sincronizando o FTS."""
        escopo = escopo_para_ticker(ticker)
        doc_id = self._garantir_documento_em(
            conn,
            escopo=escopo,
            chave=chave,
            tipo=_tipo_de_escopo(escopo),
            ticker=None if escopo == ESCOPO_NOTICIAS else ticker,
            secao=None,
            fonte=None,
            categoria=None,
            ano=None,
            mes=None,
            tipo_arquivo=None,
            url=None,
            titulo=None,
            data_publicacao=None,
            instrumento_id=None,
        )
        conn.execute(
            "INSERT INTO documento_resumo "
            "(documento_id, short_summary, long_summary, atualizado_em) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(documento_id) DO UPDATE SET "
            "short_summary = excluded.short_summary, "
            "long_summary = excluded.long_summary, "
            "atualizado_em = excluded.atualizado_em",
            (doc_id, short_summary, long_summary, self._agora()),
        )
        self._sincronizar_busca_em(conn, doc_id)

    def registrar_noticia_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        relativo: str,
        *,
        secao: str,
        titulo: str,
        data_publicacao: str,
        categoria: str,
        url: str | None = None,
    ) -> None:
        """Registra os metadados de notícia na transação recebida."""
        chave = validar_caminho_relativo(relativo)
        ano, mes = _ano_mes_caminho(chave)
        self._garantir_documento_em(
            conn,
            escopo=ESCOPO_NOTICIAS,
            chave=chave,
            tipo="noticia",
            ticker=None,
            secao=secao,
            fonte="noticias",
            categoria=categoria,
            ano=ano,
            mes=mes,
            tipo_arquivo="html",
            url=url,
            titulo=titulo,
            data_publicacao=data_publicacao,
            instrumento_id=None,
        )


