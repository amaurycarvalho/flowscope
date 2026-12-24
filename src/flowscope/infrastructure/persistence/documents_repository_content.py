"""Mixin de textos e resumos persistidos por documento."""
from __future__ import annotations

from typing import TYPE_CHECKING

from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    _tipo_de_escopo,
    escopo_para_ticker,
    validar_caminho_relativo,
)

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )


class DocumentsContentMixin:
    """Operações de texto e resumo do repositório de documentos."""

    def salvar_texto(
        self: DocumentsRepository,
        ticker: str,
        chave: str,
        texto: str,
        *,
        hash_origem: str | None = None,
    ) -> None:
        """Grava o texto extraído do documento, preservando os demais."""
        escopo = escopo_para_ticker(ticker)
        with self._manager.write_transaction() as conn:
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

    def obter_texto(
        self: DocumentsRepository, ticker: str, chave: str
    ) -> str | None:
        """Retorna o texto persistido do documento, ou ``None`` quando ausente."""
        chave_relativa = validar_caminho_relativo(chave)
        escopo = escopo_para_ticker(ticker)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT t.texto FROM documento_texto t "
                "JOIN documento d ON d.id = t.documento_id "
                "WHERE d.escopo = ? AND d.chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
        if linha is None or not isinstance(linha[0], str):
            return None
        return linha[0]

    def textos(self: DocumentsRepository, ticker: str) -> dict[str, str]:
        """Retorna o mapa chave -> texto do escopo, tolerando registros inválidos."""
        escopo = escopo_para_ticker(ticker)
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT d.chave_estavel, t.texto FROM documento_texto t "
                "JOIN documento d ON d.id = t.documento_id "
                "WHERE d.escopo = ? ORDER BY d.chave_estavel",
                (escopo,),
            ).fetchall()
        return {
            str(chave): texto
            for chave, texto in linhas
            if isinstance(texto, str)
        }

    def remover_texto(
        self: DocumentsRepository, ticker: str, chave: str
    ) -> None:
        """Remove o texto do documento; documento/resumo permanecem no slot."""
        chave_relativa = validar_caminho_relativo(chave)
        escopo = escopo_para_ticker(ticker)
        with self._manager.write_transaction() as conn:
            linha = conn.execute(
                "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
            if linha is None:
                return
            doc_id = int(linha[0])
            conn.execute(
                "DELETE FROM documento_texto WHERE documento_id = ?", (doc_id,)
            )
            self._sincronizar_busca_em(conn, doc_id)

    def salvar_resumo(
        self: DocumentsRepository,
        ticker: str,
        chave: str,
        short_summary: str,
        long_summary: str,
    ) -> None:
        """Grava os resumos do documento, preservando os demais."""
        escopo = escopo_para_ticker(ticker)
        with self._manager.write_transaction() as conn:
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

    def resumos(
        self: DocumentsRepository, ticker: str
    ) -> dict[str, tuple[str, str]]:
        """Retorna o mapa chave -> (curto, longo) do escopo."""
        escopo = escopo_para_ticker(ticker)
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT d.chave_estavel, r.short_summary, r.long_summary "
                "FROM documento_resumo r JOIN documento d ON d.id = r.documento_id "
                "WHERE d.escopo = ? ORDER BY d.chave_estavel",
                (escopo,),
            ).fetchall()
        return {
            str(chave): (
                curto if isinstance(curto, str) else "",
                longo if isinstance(longo, str) else "",
            )
            for chave, curto, longo in linhas
        }

    def obter_resumo(
        self: DocumentsRepository, ticker: str, chave: str
    ) -> tuple[str, str] | None:
        """Retorna o par de resumos persistido do documento, ou ``None``."""
        chave_relativa = validar_caminho_relativo(chave)
        escopo = escopo_para_ticker(ticker)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT r.short_summary, r.long_summary "
                "FROM documento_resumo r JOIN documento d ON d.id = r.documento_id "
                "WHERE d.escopo = ? AND d.chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
        if linha is None:
            return None
        return (
            linha[0] if isinstance(linha[0], str) else "",
            linha[1] if isinstance(linha[1], str) else "",
        )

    def remover_resumo(
        self: DocumentsRepository, ticker: str, chave: str
    ) -> None:
        """Remove o resumo do documento, preservando texto e documento."""
        chave_relativa = validar_caminho_relativo(chave)
        escopo = escopo_para_ticker(ticker)
        with self._manager.write_transaction() as conn:
            linha = conn.execute(
                "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
            if linha is None:
                return
            doc_id = int(linha[0])
            conn.execute(
                "DELETE FROM documento_resumo WHERE documento_id = ?", (doc_id,)
            )
            self._sincronizar_busca_em(conn, doc_id)

    # ── Hashes e URLs ────────────────────────────────────────────────


