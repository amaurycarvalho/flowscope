"""Repositório SQLite canônico de documentos, notícias, textos e avaliações."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.documents_codecs import DocumentosCodec
from flowscope.infrastructure.persistence.documents_decimals import documentos_codec
from flowscope.infrastructure.persistence.documents_repository_assessments import (
    DocumentsAssessmentsMixin,
)
from flowscope.infrastructure.persistence.documents_repository_content import (
    DocumentsContentMixin,
)
from flowscope.infrastructure.persistence.documents_repository_fts import (
    DocumentsFTSMixin,
)
from flowscope.infrastructure.persistence.documents_repository_import_content import (
    DocumentsImportContentMixin,
)
from flowscope.infrastructure.persistence.documents_repository_import_registry import (
    DocumentsImportRegistryMixin,
)
from flowscope.infrastructure.persistence.documents_repository_queries import (
    DocumentsQueriesMixin,
)
from flowscope.infrastructure.persistence.documents_repository_registry import (
    DocumentsRegistryMixin,
)
from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    LIMITE_CONSULTA,
    LIMITE_RESULTADOS,
    PREFIXO_ESCOPO_DOCUMENTOS,
    TAMANHO_TRECHO,
    _metadados_derivados,
    _tipo_de_escopo,
    escopo_documentos,
    escopo_para_ticker,
    normalizar_consulta,
    validar_caminho_relativo,
)
from flowscope.infrastructure.persistence.errors import PersistenceValidationError
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_instrumento_existente,
)


class DocumentsRepository(
    DocumentsContentMixin,
    DocumentsQueriesMixin,
    DocumentsRegistryMixin,
    DocumentsAssessmentsMixin,
    DocumentsFTSMixin,
    DocumentsImportContentMixin,
    DocumentsImportRegistryMixin,
):
    """Implementação SQLite dos stores do domínio ``documentos_noticias``."""

    def __init__(
        self: DocumentsRepository,
        manager: DatabaseManager,
        *,
        codec: DocumentosCodec | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Recebe o gerenciador central, o codec e o relógio injetável."""
        self._manager = manager
        self._codec = codec or DocumentosCodec(documentos_codec())
        self._now = now or (lambda: datetime.now(UTC))

    @property
    def manager(self: DocumentsRepository) -> DatabaseManager:
        """Retorna o gerenciador central de conexões."""
        return self._manager

    @property
    def codec(self: DocumentsRepository) -> DocumentosCodec:
        """Retorna o codec de domínio associado."""
        return self._codec

    def _agora(self: DocumentsRepository) -> str:
        """Retorna o instante UTC atual em ISO-8601."""
        return self._now().isoformat()

    # ── Documentos e metadados ───────────────────────────────────────

    def garantir_documento(
        self: DocumentsRepository,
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
        """Cria ou atualiza o slot lógico do documento e sua projeção."""
        with self._manager.write_transaction() as conn:
            doc_id = self._garantir_documento_em(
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
            return doc_id

    def sincronizar_catalogo(
        self: DocumentsRepository,
        *,
        escopo: str,
        ticker: str,
        documentos: Iterable[Mapping[str, object]],
    ) -> None:
        """Persistir apenas metadados de catálogo ausentes ou alterados."""
        itens: list[dict[str, object]] = []
        for arquivo in documentos:
            chave = validar_caminho_relativo(str(arquivo["chave"]))
            itens.append(
                {
                    "chave": chave,
                    "categoria": arquivo.get("categoria"),
                    "ano": arquivo.get("ano"),
                    "mes": arquivo.get("mes"),
                    "tipo_arquivo": arquivo.get("tipo_arquivo"),
                }
            )
        if not itens:
            return
        with self._manager.connection() as conn:
            existentes = {
                str(linha[0]): (linha[1], linha[2], linha[3], linha[4])
                for linha in conn.execute(
                    "SELECT chave_estavel, categoria, ano, mes, tipo_arquivo "
                    "FROM documento WHERE escopo = ? AND tipo = 'documento'",
                    (escopo,),
                )
            }
        pendentes = [
            item
            for item in itens
            if existentes.get(str(item["chave"]))
            != (
                item["categoria"],
                item["ano"],
                item["mes"],
                item["tipo_arquivo"],
            )
        ]
        if not pendentes:
            return
        with self._manager.write_transaction() as conn:
            for item in pendentes:
                self._garantir_documento_em(
                    conn,
                    escopo=escopo,
                    chave=str(item["chave"]),
                    tipo="documento",
                    ticker=ticker,
                    secao=None,
                    fonte="catalogo",
                    categoria=item["categoria"],  # type: ignore[arg-type]
                    ano=item["ano"],  # type: ignore[arg-type]
                    mes=item["mes"],  # type: ignore[arg-type]
                    tipo_arquivo=item["tipo_arquivo"],  # type: ignore[arg-type]
                    url=None,
                    titulo=None,
                    data_publicacao=None,
                    instrumento_id=None,
                )

    def _garantir_documento_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        *,
        escopo: str,
        chave: str,
        tipo: str,
        ticker: str | None,
        secao: str | None,
        fonte: str | None,
        categoria: str | None,
        ano: int | None,
        mes: int | None,
        tipo_arquivo: str | None,
        url: str | None,
        titulo: str | None,
        data_publicacao: str | None,
        instrumento_id: int | None,
    ) -> int:
        """Realiza o upsert do documento dentro da transação recebida."""
        chave_relativa = validar_caminho_relativo(chave)
        if tipo not in ("documento", "noticia"):
            raise PersistenceValidationError(f"Tipo de documento inválido: {tipo!r}")
        derivados = _metadados_derivados(escopo, chave_relativa, ticker)
        valores = {
            "ticker": ticker if ticker is not None else derivados["ticker"],
            "secao": secao,
            "fonte": fonte,
            "categoria": categoria,
            "ano": ano if ano is not None else derivados["ano"],
            "mes": mes if mes is not None else derivados["mes"],
            "tipo_arquivo": (
                tipo_arquivo
                if tipo_arquivo is not None
                else derivados["tipo_arquivo"]
            ),
            "url": url,
            "titulo": titulo,
            "data_publicacao": data_publicacao,
        }
        existente = conn.execute(
            "SELECT id, instrumento_id FROM documento "
            "WHERE escopo = ? AND chave_estavel = ?",
            (escopo, chave_relativa),
        ).fetchone()
        agora = self._agora()
        if existente is not None:
            doc_id = int(existente[0])
            instrumento_final = (
                instrumento_id
                if instrumento_id is not None
                else existente[1]
            )
            conn.execute(
                "UPDATE documento SET tipo = ?, ticker = COALESCE(?, ticker), "
                "secao = COALESCE(?, secao), fonte = COALESCE(?, fonte), "
                "categoria = COALESCE(?, categoria), ano = COALESCE(?, ano), "
                "mes = COALESCE(?, mes), "
                "tipo_arquivo = COALESCE(?, tipo_arquivo), "
                "url = COALESCE(?, url), titulo = COALESCE(?, titulo), "
                "data_publicacao = COALESCE(?, data_publicacao), "
                "instrumento_id = ?, atualizado_em = ? WHERE id = ?",
                (
                    tipo,
                    valores["ticker"],
                    valores["secao"],
                    valores["fonte"],
                    valores["categoria"],
                    valores["ano"],
                    valores["mes"],
                    valores["tipo_arquivo"],
                    valores["url"],
                    valores["titulo"],
                    valores["data_publicacao"],
                    instrumento_final,
                    agora,
                    doc_id,
                ),
            )
        else:
            instrumento_final = self._resolver_instrumento(
                conn, instrumento_id, valores["ticker"]
            )
            cursor = conn.execute(
                "INSERT INTO documento (escopo, chave_estavel, tipo, ticker, "
                "secao, fonte, categoria, ano, mes, tipo_arquivo, url, titulo, "
                "data_publicacao, instrumento_id, criado_em, atualizado_em) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    escopo,
                    chave_relativa,
                    tipo,
                    valores["ticker"],
                    valores["secao"],
                    valores["fonte"],
                    valores["categoria"],
                    valores["ano"],
                    valores["mes"],
                    valores["tipo_arquivo"],
                    valores["url"],
                    valores["titulo"],
                    valores["data_publicacao"],
                    instrumento_final,
                    agora,
                    agora,
                ),
            )
            doc_id = int(cursor.lastrowid)
        self._reapontar_registros(conn, escopo, chave_relativa, doc_id)
        self._sincronizar_busca_em(conn, doc_id)
        return doc_id

    @staticmethod
    def _resolver_instrumento(
        conn: sqlite3.Connection,
        instrumento_id: int | None,
        ticker: str | None,
    ) -> int | None:
        """Resolve o instrumento existente pelo ticker, sem inventar identidade."""
        if instrumento_id is not None or not ticker:
            return instrumento_id
        valor, _ = resolver_instrumento_existente(conn, ticker)
        return valor

    def registrar_conteudo(
        self: DocumentsRepository,
        *,
        escopo: str,
        chave: str,
        hash_sha256: str,
        tamanho: int | None = None,
        origem: str | None = None,
    ) -> int:
        """Registra uma versão de conteúdo do documento e devolve o id."""
        with self._manager.write_transaction() as conn:
            doc_id = self._garantir_documento_em(
                conn,
                escopo=escopo,
                chave=chave,
                tipo=_tipo_de_escopo(escopo),
                ticker=None,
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
                "INSERT INTO documento_conteudo "
                "(documento_id, hash_sha256, tamanho, origem, registrado_em) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(documento_id, hash_sha256) DO UPDATE SET "
                "tamanho = COALESCE(excluded.tamanho, tamanho), "
                "origem = COALESCE(excluded.origem, origem)",
                (doc_id, hash_sha256, tamanho, origem, self._agora()),
            )
            return doc_id

    def metadados(
        self: DocumentsRepository, *, escopo: str, chave: str
    ) -> dict[str, object] | None:
        """Retorna os metadados persistidos de um documento, se existirem."""
        chave_relativa = validar_caminho_relativo(chave)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT id, escopo, chave_estavel, tipo, ticker, secao, fonte, "
                "categoria, ano, mes, tipo_arquivo, url, titulo, "
                "data_publicacao, instrumento_id FROM documento "
                "WHERE escopo = ? AND chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
        if linha is None:
            return None
        colunas = (
            "id",
            "escopo",
            "chave_estavel",
            "tipo",
            "ticker",
            "secao",
            "fonte",
            "categoria",
            "ano",
            "mes",
            "tipo_arquivo",
            "url",
            "titulo",
            "data_publicacao",
            "instrumento_id",
        )
        return dict(zip(colunas, linha, strict=True))

    def listar_documentos(
        self: DocumentsRepository,
        *,
        escopo: str | None = None,
        ticker: str | None = None,
        secao: str | None = None,
    ) -> list[dict[str, object]]:
        """Lista os metadados persistidos com filtros opcionais."""
        clausulas: list[str] = []
        parametros: list[object] = []
        if escopo is not None:
            clausulas.append("escopo = ?")
            parametros.append(escopo)
        if ticker is not None:
            clausulas.append("ticker = ?")
            parametros.append(ticker.strip().upper())
        if secao is not None:
            clausulas.append("secao = ?")
            parametros.append(secao)
        sql = "SELECT id, escopo, chave_estavel, tipo, ticker, secao, fonte, categoria, ano, mes, tipo_arquivo, url, titulo, data_publicacao, instrumento_id FROM documento"
        if clausulas:
            sql += " WHERE " + " AND ".join(clausulas)
        sql += " ORDER BY escopo, chave_estavel"
        with self._manager.connection() as conn:
            linhas = conn.execute(sql, parametros).fetchall()
        colunas = (
            "id", "escopo", "chave_estavel", "tipo", "ticker", "secao",
            "fonte", "categoria", "ano", "mes", "tipo_arquivo", "url",
            "titulo", "data_publicacao", "instrumento_id",
        )
        return [dict(zip(colunas, linha, strict=True)) for linha in linhas]

    def remover_documento(
        self: DocumentsRepository, *, escopo: str, chave: str
    ) -> None:
        """Remove o documento, derivados, registros de hash/URL e FTS."""
        chave_relativa = validar_caminho_relativo(chave)
        with self._manager.write_transaction() as conn:
            linha = conn.execute(
                "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
                (escopo, chave_relativa),
            ).fetchone()
            if linha is None:
                conn.execute(
                    "DELETE FROM documento_hash_registro "
                    "WHERE escopo = ? AND caminho_relativo = ?",
                    (escopo, chave_relativa),
                )
                conn.execute(
                    "DELETE FROM documento_url_registro "
                    "WHERE escopo = ? AND caminho_relativo = ?",
                    (escopo, chave_relativa),
                )
                return
            doc_id = int(linha[0])
            self._remover_do_indice(conn, doc_id)
            conn.execute(
                "DELETE FROM documento_hash_registro "
                "WHERE escopo = ? AND (caminho_relativo = ? OR documento_id = ?)",
                (escopo, chave_relativa, doc_id),
            )
            conn.execute(
                "DELETE FROM documento_url_registro "
                "WHERE escopo = ? AND (caminho_relativo = ? OR documento_id = ?)",
                (escopo, chave_relativa, doc_id),
            )
            conn.execute("DELETE FROM documento WHERE id = ?", (doc_id,))

    # ── Textos e resumos ─────────────────────────────────────────────

    def path_for_store(self: DocumentsRepository) -> str:
        """Expõe o caminho lógico do banco para diagnóstico/testes."""
        return str(self._manager.db_path)



__all__ = [
    "ESCOPO_NOTICIAS",
    "LIMITE_CONSULTA",
    "LIMITE_RESULTADOS",
    "PREFIXO_ESCOPO_DOCUMENTOS",
    "TAMANHO_TRECHO",
    "DocumentsRepository",
    "escopo_documentos",
    "escopo_para_ticker",
    "normalizar_consulta",
    "validar_caminho_relativo",
]
