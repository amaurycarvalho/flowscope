"""Mixin da projeção pesquisável e consulta FTS5 de documentos."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

import sqlite3
from collections.abc import Mapping

from flowscope.infrastructure.persistence.documents_repository_utils import (
    normalizar_consulta,
)


class DocumentsFTSMixin:
    """Sincronização, rebuild e consulta lexical do índice FTS5."""

    def _sincronizar_busca_em(
        self: DocumentsRepository, conn: sqlite3.Connection, doc_id: int
    ) -> None:
        """Sincroniza a projeção e o FTS do documento na transação corrente."""
        doc = conn.execute(
            "SELECT escopo, chave_estavel, titulo FROM documento WHERE id = ?",
            (doc_id,),
        ).fetchone()
        antiga = conn.execute(
            "SELECT titulo, resumo, texto FROM documento_busca "
            "WHERE documento_id = ?",
            (doc_id,),
        ).fetchone()
        if antiga is not None:
            conn.execute(
                "INSERT INTO documento_busca_fts"
                "(documento_busca_fts, rowid, titulo, resumo, texto) "
                "VALUES ('delete', ?, ?, ?, ?)",
                (doc_id, antiga[0], antiga[1], antiga[2]),
            )
        if doc is None:
            conn.execute(
                "DELETE FROM documento_busca WHERE documento_id = ?", (doc_id,)
            )
            return
        resumo = conn.execute(
            "SELECT short_summary, long_summary FROM documento_resumo "
            "WHERE documento_id = ?",
            (doc_id,),
        ).fetchone()
        texto = conn.execute(
            "SELECT texto FROM documento_texto WHERE documento_id = ?",
            (doc_id,),
        ).fetchone()
        titulo_valor = str(doc[2] or "")
        resumo_valor = ""
        if resumo is not None:
            longo = resumo[1] if isinstance(resumo[1], str) else ""
            curto = resumo[0] if isinstance(resumo[0], str) else ""
            resumo_valor = longo or curto
        texto_valor = (
            texto[0] if texto is not None and isinstance(texto[0], str) else ""
        )
        conn.execute(
            "INSERT INTO documento_busca "
            "(documento_id, escopo, ticker, secao, caminho_estavel, titulo, "
            "resumo, texto, atualizado_em) "
            "SELECT id, escopo, ticker, secao, chave_estavel, ?, ?, ?, ? "
            "FROM documento WHERE id = ? "
            "ON CONFLICT(documento_id) DO UPDATE SET "
            "escopo = excluded.escopo, ticker = excluded.ticker, "
            "secao = excluded.secao, caminho_estavel = excluded.caminho_estavel, "
            "titulo = excluded.titulo, resumo = excluded.resumo, "
            "texto = excluded.texto, atualizado_em = excluded.atualizado_em",
            (
                titulo_valor,
                resumo_valor,
                texto_valor,
                self._agora(),
                doc_id,
            ),
        )
        conn.execute(
            "INSERT INTO documento_busca_fts(rowid, titulo, resumo, texto) "
            "VALUES (?, ?, ?, ?)",
            (doc_id, titulo_valor, resumo_valor, texto_valor),
        )

    def _remover_do_indice(
        self: DocumentsRepository, conn: sqlite3.Connection, doc_id: int
    ) -> None:
        """Remove a projeção e a entrada FTS do documento."""
        antiga = conn.execute(
            "SELECT titulo, resumo, texto FROM documento_busca "
            "WHERE documento_id = ?",
            (doc_id,),
        ).fetchone()
        if antiga is not None:
            conn.execute(
                "INSERT INTO documento_busca_fts"
                "(documento_busca_fts, rowid, titulo, resumo, texto) "
                "VALUES ('delete', ?, ?, ?, ?)",
                (doc_id, antiga[0], antiga[1], antiga[2]),
            )
        conn.execute(
            "DELETE FROM documento_busca WHERE documento_id = ?", (doc_id,)
        )

    def reconstruir_fts(self: DocumentsRepository) -> None:
        """Reconstrói projeção e índice FTS a partir do conteúdo persistido."""
        with self._manager.write_transaction() as conn:
            conn.execute("DELETE FROM documento_busca")
            conn.execute(
                "INSERT INTO documento_busca_fts(documento_busca_fts) "
                "VALUES ('delete-all')"
            )
            linhas = conn.execute(
                "SELECT id FROM documento ORDER BY id"
            ).fetchall()
            for (doc_id,) in linhas:
                self._sincronizar_busca_em(conn, int(doc_id))

    def contar_busca(self: DocumentsRepository) -> int:
        """Retorna o número de documentos no índice FTS."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM documento_busca_fts"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def buscar_lexical(
        self: DocumentsRepository,
        *,
        consulta: str,
        filtro: Mapping[str, object] | None = None,
    ) -> list[dict[str, object]]:
        """Executa a consulta FTS sanitizada e retorna linhas ordenadas."""
        expressao, termos = normalizar_consulta(consulta)
        filtro = dict(filtro or {})
        escopo = filtro.get("escopo")
        ticker = filtro.get("ticker")
        secao = filtro.get("secao")
        sql = (
            "SELECT b.documento_id, b.escopo, b.ticker, b.secao, "
            "b.caminho_estavel, b.titulo, b.resumo, b.texto, "
            "bm25(documento_busca_fts, 10.0, 5.0, 1.0) AS rank "
            "FROM documento_busca_fts "
            "JOIN documento_busca b ON b.documento_id = documento_busca_fts.rowid "
            "WHERE documento_busca_fts MATCH ? "
            "AND (? IS NULL OR b.escopo = ?) "
            "AND (? IS NULL OR b.ticker = ?) "
            "AND (? IS NULL OR b.secao = ?) "
            "ORDER BY rank ASC, b.caminho_estavel ASC, b.documento_id ASC"
        )
        parametros = [
            expressao,
            escopo,
            escopo,
            ticker,
            ticker,
            secao,
            secao,
        ]
        with self._manager.connection() as conn:
            linhas = conn.execute(sql, parametros).fetchall()
        return [
            {
                "documento_id": int(linha[0]),
                "escopo": str(linha[1]),
                "ticker": linha[2],
                "secao": linha[3],
                "chave_estavel": str(linha[4]),
                "titulo": str(linha[5] or ""),
                "resumo": str(linha[6] or ""),
                "texto": str(linha[7] or ""),
                "rank": float(linha[8]),
                "termos": termos,
            }
            for linha in linhas
        ]

    # ── Operações na transação recebida (importação/escritores) ──────


