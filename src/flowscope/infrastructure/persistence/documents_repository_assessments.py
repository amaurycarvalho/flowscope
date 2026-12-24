"""Mixin de guidance, inferências e vínculos por documento."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

import sqlite3
from pathlib import Path

from flowscope.domain.fii.guidance import AvaliacaoGuidance, Guidance
from flowscope.domain.renda_fixa import CarteiraInferencias
from flowscope.infrastructure.persistence.documents_repository_utils import (
    _corrente_guidance,
    _relativo_possivel,
    escopo_documentos,
)
from flowscope.infrastructure.persistence.errors import PersistenceValidationError


class DocumentsAssessmentsMixin:
    """Operações de ledger de guidance, inferências e vínculos."""

    def _resolver_documento_para_chave(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        ticker: str,
        chave: str,
        caminho_pdf: str | None,
    ) -> int | None:
        """Reconcilia a identidade do RG para o documento canônico quando possível."""
        linha = conn.execute(
            "SELECT d.id FROM documento_conteudo c "
            "JOIN documento d ON d.id = c.documento_id "
            "WHERE c.hash_sha256 = ? LIMIT 1",
            (chave,),
        ).fetchone()
        if linha is not None:
            return int(linha[0])
        for candidato in (chave, caminho_pdf):
            if not candidato:
                continue
            normalizado = _relativo_possivel(candidato)
            if normalizado is None:
                continue
            linha = conn.execute(
                "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
                (escopo_documentos(ticker), normalizado),
            ).fetchone()
            if linha is not None:
                return int(linha[0])
        return None

    def salvar_guidance_avaliacao(
        self: DocumentsRepository,
        ticker: str,
        chave: str,
        avaliacao: AvaliacaoGuidance,
    ) -> None:
        """Grava a avaliação do RG no ledger persistido do ticker."""
        alvo = ticker.strip().upper()
        chave_rg = (chave or "").strip()
        if not alvo or not chave_rg:
            raise PersistenceValidationError("Ticker e chave do RG são obrigatórios")
        valores = self._codec.avaliacao_para_valores(avaliacao)
        with self._manager.write_transaction() as conn:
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
                "'sqlite', ?, ?) "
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

    def avaliacoes_guidance(
        self: DocumentsRepository, ticker: str
    ) -> dict[str, AvaliacaoGuidance]:
        """Retorna o mapa chave -> avaliação do ledger persistido do ticker."""
        alvo = ticker.strip().upper()
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT chave_rg, metodo, data_relatorio, caminho_pdf, valor_min, "
                "valor_max, periodo, guidance_presente, avaliado_em, "
                "prompt_version, modelo FROM guidance_avaliacao "
                "WHERE ticker = ? ORDER BY chave_rg",
                (alvo,),
            ).fetchall()
        resultado: dict[str, AvaliacaoGuidance] = {}
        for linha in linhas:
            avaliacao = self._codec.avaliacao_de_linha(linha[1:])
            if avaliacao is not None:
                resultado[str(linha[0])] = avaliacao
        return resultado

    def guidance_corrente(
        self: DocumentsRepository, ticker: str
    ) -> Guidance | None:
        """Deriva o guidance corrente das avaliações persistidas."""
        return _corrente_guidance(self.avaliacoes_guidance(ticker))

    # ── Inferências de direitos e obrigações ─────────────────────────

    def _resolver_documento_por_chave_relativa(
        self: DocumentsRepository,
        conn: sqlite3.Connection,
        ticker: str,
        chave_documento: str,
    ) -> int | None:
        """Resolve ``documento_id`` pela chave relativa do documento de origem."""
        normalizado = _relativo_possivel(chave_documento)
        if normalizado is None:
            return None
        linha = conn.execute(
            "SELECT id FROM documento WHERE escopo = ? AND chave_estavel = ?",
            (escopo_documentos(ticker), normalizado),
        ).fetchone()
        return int(linha[0]) if linha is not None else None

    def gravar_inferencias(
        self: DocumentsRepository, carteira: CarteiraInferencias
    ) -> None:
        """Substitui atomicamente as inferências do ticker no repositório."""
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
        with self._manager.write_transaction() as conn:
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

    def ler_inferencias(
        self: DocumentsRepository, ticker: str
    ) -> CarteiraInferencias | None:
        """Lê as inferências persistidas do ticker, tolerando linhas inválidas."""
        alvo = ticker.strip().upper()
        with self._manager.connection() as conn:
            cabecalho = conn.execute(
                "SELECT parser_version, adquirido_em "
                "FROM direitos_obrigacoes_inferencia_cabecalho WHERE ticker = ?",
                (alvo,),
            ).fetchone()
            linhas = conn.execute(
                "SELECT tipo, papel, descricao, documento_origem, "
                "chave_documento, hash_resumo, trecho, confianca, "
                "data_referencia, fonte, identificacao "
                "FROM direitos_obrigacoes_inferencia WHERE ticker = ? "
                "ORDER BY id",
                (alvo,),
            ).fetchall()
        if cabecalho is None:
            if not linhas:
                return None
            parser_version = ""
            adquirido_em = ""
        else:
            parser_version = str(cabecalho[0] or "")
            adquirido_em = str(cabecalho[1] or "")
        itens = []
        for linha in linhas:
            item = self._codec.inferencia_de_linha(linha)
            if item is not None:
                itens.append(item)
        return CarteiraInferencias(
            ticker=alvo,
            parser_version=parser_version,
            adquirido_em=adquirido_em,
            itens=tuple(itens),
        )

    def caminho(self: DocumentsRepository, ticker: str) -> Path:
        """Retorna um caminho lógico estável para compatibilidade da porta."""
        return Path("sqlite") / "documentos_noticias" / f"{ticker.strip().upper()}.db"

    # ── Vínculos ─────────────────────────────────────────────────────

    def vincular(
        self: DocumentsRepository,
        documento_id: int,
        *,
        tipo: str,
        referencia: str,
        origem: str,
    ) -> None:
        """Registra um vínculo do documento com ativo/evento/evidência."""
        with self._manager.write_transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO documento_vinculo "
                "(documento_id, tipo, referencia, origem, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (documento_id, tipo, referencia, origem, self._agora()),
            )

    def vinculos_documento(
        self: DocumentsRepository, documento_id: int
    ) -> list[dict[str, object]]:
        """Lista os vínculos persistidos de um documento."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT tipo, referencia, origem FROM documento_vinculo "
                "WHERE documento_id = ? ORDER BY tipo, referencia, origem",
                (documento_id,),
            ).fetchall()
        return [
            {"tipo": str(tipo), "referencia": str(ref), "origem": str(origem)}
            for tipo, ref, origem in linhas
        ]

    def reconciliar_evidencias_proventos(self: DocumentsRepository) -> int:
        """Reconcilia evidências de proventos por caminho à identidade canônica."""
        criados = 0
        with self._manager.write_transaction() as conn:
            linhas = conn.execute(
                "SELECT e.id, e.documento_relativo, d.id "
                "FROM provento_evidencia e "
                "JOIN documento d ON d.chave_estavel = e.documento_relativo "
                "WHERE e.documento_relativo IS NOT NULL"
            ).fetchall()
            for evidencia_id, _relativo, doc_id in linhas:
                cursor = conn.execute(
                    "INSERT OR IGNORE INTO documento_vinculo "
                    "(documento_id, tipo, referencia, origem, criado_em) "
                    "VALUES (?, 'provento_evidencia', ?, 'provento_evidencia', ?)",
                    (int(doc_id), str(evidencia_id), self._agora()),
                )
                criados += max(0, cursor.rowcount)
        return criados

    # ── Projeção pesquisável e FTS5 ──────────────────────────────────


