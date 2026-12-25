"""Mixin de registros de hash, URL e índice de notícias."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

import sqlite3
from collections.abc import Iterable, Mapping

from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    _ano_mes_caminho,
    validar_caminho_relativo,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)


class DocumentsRegistryMixin:
    """Operações de hash/URL e índice de notícias persistidos."""

    def _reapontar_registros(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        escopo: str,
        chave: str,
        doc_id: int,
    ) -> None:
        """Vincula registros de hash/URL do caminho ao documento canônico."""
        conn.execute(
            "UPDATE documento_hash_registro SET documento_id = ? "
            "WHERE escopo = ? AND caminho_relativo = ?",
            (doc_id, escopo, chave),
        )
        conn.execute(
            "UPDATE documento_url_registro SET documento_id = ? "
            "WHERE escopo = ? AND caminho_relativo = ?",
            (doc_id, escopo, chave),
        )

    def canonico_hash(
        self: DocumentsRepository, escopo: str, digest: str
    ) -> str | None:
        """Retorna o caminho relativo canônico do hash, ou ``None``."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT caminho_relativo FROM documento_hash_registro "
                "WHERE escopo = ? AND hash_sha256 = ?",
                (escopo, digest),
            ).fetchone()
        return str(linha[0]) if linha is not None else None

    def hash_de_relativo(
        self: DocumentsRepository, escopo: str, relativo: str
    ) -> str | None:
        """Retorna o hash registrado para o caminho relativo, ou ``None``."""
        relativo_valor = validar_caminho_relativo(relativo)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT hash_sha256 FROM documento_hash_registro "
                "WHERE escopo = ? AND caminho_relativo = ? ORDER BY criado_em",
                (escopo, relativo_valor),
            ).fetchone()
        return str(linha[0]) if linha is not None else None

    def hashes(
        self: DocumentsRepository, escopo: str
    ) -> dict[str, str]:
        """Retorna o mapa hash -> caminho relativo do escopo."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT hash_sha256, caminho_relativo FROM documento_hash_registro "
                "WHERE escopo = ? ORDER BY hash_sha256",
                (escopo,),
            ).fetchall()
        return {str(digest): str(caminho) for digest, caminho in linhas}

    def registrar_hash(
        self: DocumentsRepository, escopo: str, digest: str, relativo: str
    ) -> None:
        """Registra o primeiro caminho canônico de um hash no escopo."""
        digest_valor = (digest or "").strip()
        relativo_valor = validar_caminho_relativo(relativo)
        if not digest_valor:
            raise PersistenceValidationError("Hash SHA-256 não informado")
        with self._manager.write_transaction() as conn:
            existente = conn.execute(
                "SELECT caminho_relativo FROM documento_hash_registro "
                "WHERE escopo = ? AND hash_sha256 = ?",
                (escopo, digest_valor),
            ).fetchone()
            if existente is not None:
                return
            doc = conn.execute(
                "SELECT id FROM documento "
                "WHERE escopo = ? AND chave_estavel = ?",
                (escopo, relativo_valor),
            ).fetchone()
            conn.execute(
                "INSERT INTO documento_hash_registro "
                "(escopo, hash_sha256, caminho_relativo, documento_id, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    escopo,
                    digest_valor,
                    relativo_valor,
                    int(doc[0]) if doc is not None else None,
                    self._agora(),
                ),
            )

    def remover_hash(
        self: DocumentsRepository, escopo: str, digest: str
    ) -> None:
        """Remove a entrada do hash informado."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "DELETE FROM documento_hash_registro "
                "WHERE escopo = ? AND hash_sha256 = ?",
                (escopo, digest),
            )

    def remover_hash_relativo(
        self: DocumentsRepository, escopo: str, relativo: str
    ) -> None:
        """Remove entradas de hash apontando para o caminho relativo."""
        relativo_valor = validar_caminho_relativo(relativo)
        with self._manager.write_transaction() as conn:
            conn.execute(
                "DELETE FROM documento_hash_registro "
                "WHERE escopo = ? AND caminho_relativo = ?",
                (escopo, relativo_valor),
            )

    def canonico_url(
        self: DocumentsRepository, escopo: str, url: str
    ) -> str | None:
        """Retorna o caminho relativo canônico da URL, ou ``None``."""
        chave = (url or "").strip()
        if not chave:
            return None
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT caminho_relativo FROM documento_url_registro "
                "WHERE escopo = ? AND url = ?",
                (escopo, chave),
            ).fetchone()
        return str(linha[0]) if linha is not None else None

    def urls(self: DocumentsRepository, escopo: str) -> dict[str, str]:
        """Retorna o mapa URL -> caminho relativo do escopo."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT url, caminho_relativo FROM documento_url_registro "
                "WHERE escopo = ? ORDER BY url",
                (escopo,),
            ).fetchall()
        return {str(url): str(caminho) for url, caminho in linhas}

    def registrar_url(
        self: DocumentsRepository, escopo: str, url: str, relativo: str
    ) -> None:
        """Registra a URL normalizada apontando para o caminho relativo."""
        chave = (url or "").strip()
        if not chave:
            return
        relativo_valor = validar_caminho_relativo(relativo)
        with self._manager.write_transaction() as conn:
            existente = conn.execute(
                "SELECT 1 FROM documento_url_registro WHERE escopo = ? AND url = ?",
                (escopo, chave),
            ).fetchone()
            if existente is not None:
                return
            doc = conn.execute(
                "SELECT id FROM documento "
                "WHERE escopo = ? AND chave_estavel = ?",
                (escopo, relativo_valor),
            ).fetchone()
            conn.execute(
                "INSERT INTO documento_url_registro "
                "(escopo, url, caminho_relativo, documento_id, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    escopo,
                    chave,
                    relativo_valor,
                    int(doc[0]) if doc is not None else None,
                    self._agora(),
                ),
            )

    def remover_url(
        self: DocumentsRepository, escopo: str, url: str
    ) -> None:
        """Remove a entrada da URL informada."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "DELETE FROM documento_url_registro WHERE escopo = ? AND url = ?",
                (escopo, (url or "").strip()),
            )

    def remover_url_relativo(
        self: DocumentsRepository, escopo: str, relativo: str
    ) -> None:
        """Remove URLs que apontam para o caminho relativo."""
        relativo_valor = validar_caminho_relativo(relativo)
        with self._manager.write_transaction() as conn:
            conn.execute(
                "DELETE FROM documento_url_registro "
                "WHERE escopo = ? AND caminho_relativo = ?",
                (escopo, relativo_valor),
            )

    # ── Índice de notícias ───────────────────────────────────────────

    def registrar_noticia(
        self: DocumentsRepository,
        relativo: str,
        *,
        secao: str,
        titulo: str,
        data_publicacao: str,
        categoria: str,
        url: str | None = None,
    ) -> None:
        """Registra os metadados de exibição de uma notícia cacheada."""
        chave = validar_caminho_relativo(relativo)
        ano, mes = _ano_mes_caminho(chave)
        self.garantir_documento(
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
        )

    def registrar_noticias_lote(
        self: DocumentsRepository,
        registros: Iterable[Mapping[str, object]],
        *,
        geral_mais_antiga: str | None = None,
        geral_referencia: str | None = None,
    ) -> None:
        """Registra metadados e marcadores da carga em uma única transação."""
        with self._manager.write_transaction() as conn:
            for item in registros:
                chave = validar_caminho_relativo(str(item.get("relativo", "")))
                ano, mes = _ano_mes_caminho(chave)
                self._garantir_documento_em(
                    conn,
                    escopo=ESCOPO_NOTICIAS,
                    chave=chave,
                    tipo="noticia",
                    ticker=None,
                    secao=str(item.get("secao", "")),
                    fonte="noticias",
                    categoria=str(item.get("categoria", "")),
                    ano=ano,
                    mes=mes,
                    tipo_arquivo="html",
                    url=item.get("url") if isinstance(item.get("url"), str) else None,
                    titulo=str(item.get("titulo", "")),
                    data_publicacao=str(item.get("data_publicacao", "")),
                    instrumento_id=None,
                )
            self._atualizar_marcador_em(conn, "geral_mais_antiga", geral_mais_antiga, minimo=True)
            self._atualizar_marcador_em(conn, "geral_referencia", geral_referencia, minimo=False)

    def itens_noticias(self: DocumentsRepository) -> dict[str, dict[str, object]]:
        """Retorna os metadados persistidos das notícias por caminho relativo."""
        linhas = self.listar_documentos(escopo=ESCOPO_NOTICIAS)
        return {
            str(item["chave_estavel"]): {
                "secao": item["secao"] or "",
                "titulo": item["titulo"] or "",
                "data_publicacao": item["data_publicacao"] or "",
                "categoria": item["categoria"] or "",
                "url": item["url"],
            }
            for item in linhas
            if item["tipo"] == "noticia"
        }

    def remover_noticia(self: DocumentsRepository, relativo: str) -> None:
        """Remove a notícia do índice persistido e dos derivados."""
        self.remover_documento(escopo=ESCOPO_NOTICIAS, chave=relativo)

    def marcador_noticias(
        self: DocumentsRepository, chave: str
    ) -> str | None:
        """Retorna o valor de um marcador da carga incremental de notícias."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT valor FROM noticias_indice_marcador WHERE chave = ?",
                (chave,),
            ).fetchone()
        return str(linha[0]) if linha is not None else None

    def definir_marcador_noticias(
        self: DocumentsRepository, chave: str, valor: str
    ) -> None:
        """Define um marcador da carga incremental de notícias."""
        with self._manager.write_transaction() as conn:
            self._atualizar_marcador_em(conn, chave, valor, minimo=False)

    def _atualizar_marcador_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        chave: str,
        valor: str | None,
        *,
        minimo: bool,
    ) -> None:
        """Aplica um marcador, mantendo o menor quando ``minimo`` for verdadeiro."""
        if not valor:
            return
        atual = conn.execute(
            "SELECT valor FROM noticias_indice_marcador WHERE chave = ?",
            (chave,),
        ).fetchone()
        if atual is not None:
            if minimo and str(atual[0]) <= valor:
                return
            conn.execute(
                "UPDATE noticias_indice_marcador SET valor = ?, atualizado_em = ? "
                "WHERE chave = ?",
                (valor, self._agora(), chave),
            )
            return
        conn.execute(
            "INSERT INTO noticias_indice_marcador (chave, valor, atualizado_em) "
            "VALUES (?, ?, ?)",
            (chave, valor, self._agora()),
        )

    # ── Guidance ─────────────────────────────────────────────────────


