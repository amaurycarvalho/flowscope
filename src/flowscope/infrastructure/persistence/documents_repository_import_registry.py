"""Mixin de operações de escrita na transação de importação (registros)."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

import sqlite3

from flowscope.domain.fii.guidance import AvaliacaoGuidance
from flowscope.domain.renda_fixa import CarteiraInferencias
from flowscope.infrastructure.persistence.documents_repository_utils import (
    validar_caminho_relativo,
)
from flowscope.infrastructure.persistence.errors import PersistenceValidationError


class DocumentsImportRegistryMixin:
    """Registro de hash, URL, guidance e inferências em transação."""

    def registrar_hash_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        escopo: str,
        digest: str,
        relativo: str,
    ) -> None:
        """Registra o primeiro hash canônico na transação recebida."""
        digest_valor = (digest or "").strip()
        relativo_valor = validar_caminho_relativo(relativo)
        if not digest_valor:
            raise PersistenceValidationError("Hash SHA-256 não informado")
        existente = conn.execute(
            "SELECT 1 FROM documento_hash_registro "
            "WHERE escopo = ? AND hash_sha256 = ?",
            (escopo, digest_valor),
        ).fetchone()
        if existente is not None:
            return
        doc = conn.execute(
            "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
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

    def registrar_url_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        escopo: str,
        url: str,
        relativo: str,
    ) -> None:
        """Registra a URL canônica na transação recebida."""
        chave = (url or "").strip()
        if not chave:
            return
        relativo_valor = validar_caminho_relativo(relativo)
        existente = conn.execute(
            "SELECT 1 FROM documento_url_registro WHERE escopo = ? AND url = ?",
            (escopo, chave),
        ).fetchone()
        if existente is not None:
            return
        doc = conn.execute(
            "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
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

    def salvar_guidance_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        ticker: str,
        chave: str,
        avaliacao: AvaliacaoGuidance,
    ) -> None:
        """Grava a avaliação de guidance na transação recebida."""
        alvo = ticker.strip().upper()
        chave_rg = (chave or "").strip()
        if not alvo or not chave_rg:
            raise PersistenceValidationError("Ticker e chave do RG são obrigatórios")
        valores = self._codec.avaliacao_para_valores(avaliacao)
        doc_id = self._resolver_documento_para_chave(
            conn, alvo, chave_rg, avaliacao.caminho_pdf
        )
        agora = self._agora()
        conn.execute(
            "INSERT INTO guidance_avaliacao "
            "(ticker, chave_rg, documento_id, metodo, data_relatorio, "
            "caminho_pdf, valor_min, valor_max, periodo, guidance_presente, "
            "avaliado_em, prompt_version, modelo, origem, criado_em, "
            "atualizado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "'importado', ?, ?) "
            "ON CONFLICT(ticker, chave_rg) DO UPDATE SET "
            "documento_id = excluded.documento_id, "
            "metodo = excluded.metodo, "
            "data_relatorio = excluded.data_relatorio, "
            "caminho_pdf = excluded.caminho_pdf, "
            "valor_min = excluded.valor_min, "
            "valor_max = excluded.valor_max, "
            "periodo = excluded.periodo, "
            "guidance_presente = excluded.guidance_presente, "
            "avaliado_em = excluded.avaliado_em, "
            "prompt_version = excluded.prompt_version, "
            "modelo = excluded.modelo, atualizado_em = excluded.atualizado_em",
            (
                alvo,
                chave_rg,
                doc_id,
                valores["metodo"],
                valores["data_relatorio"],
                valores["caminho_pdf"],
                valores["valor_min"],
                valores["valor_max"],
                valores["periodo"],
                valores["guidance_presente"],
                valores["avaliado_em"],
                valores["prompt_version"],
                valores["modelo"],
                agora,
                agora,
            ),
        )

    def gravar_inferencias_em(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        carteira: CarteiraInferencias,
    ) -> None:
        """Substitui as inferências do ticker na transação recebida."""
        alvo = carteira.ticker.strip().upper()
        if not alvo:
            raise PersistenceValidationError("Ticker das inferências não informado")
        valores_itens = [
            self._codec.inferencia_para_valores(
                item,
                ticker=alvo,
                parser_version=carteira.parser_version,
                adquirido_em=carteira.adquirido_em,
            )
            for item in carteira.itens
        ]
        agora = self._agora()
        conn.execute(
            "DELETE FROM direitos_obrigacoes_inferencia WHERE ticker = ?",
            (alvo,),
        )
        for valores in valores_itens:
            doc_id = self._resolver_documento_por_chave_relativa(
                conn, alvo, str(valores["chave_documento"])
            )
            conn.execute(
                "INSERT INTO direitos_obrigacoes_inferencia "
                "(ticker, documento_id, documento_origem, chave_documento, "
                "hash_resumo, parser_version, adquirido_em, tipo, papel, "
                "descricao, trecho, confianca, data_referencia, fonte, "
                "identificacao, criado_em, atualizado_em) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    valores["ticker"],
                    doc_id,
                    valores["documento_origem"],
                    valores["chave_documento"],
                    valores["hash_resumo"],
                    valores["parser_version"],
                    valores["adquirido_em"],
                    valores["tipo"],
                    valores["papel"],
                    valores["descricao"],
                    valores["trecho"],
                    valores["confianca"],
                    valores["data_referencia"],
                    valores["fonte"],
                    valores["identificacao"],
                    agora,
                    agora,
                ),
            )
        conn.execute(
            "INSERT INTO direitos_obrigacoes_inferencia_cabecalho "
            "(ticker, parser_version, adquirido_em, atualizado_em) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(ticker) DO UPDATE SET "
            "parser_version = excluded.parser_version, "
            "adquirido_em = excluded.adquirido_em, "
            "atualizado_em = excluded.atualizado_em",
            (alvo, carteira.parser_version, carteira.adquirido_em, agora),
        )


