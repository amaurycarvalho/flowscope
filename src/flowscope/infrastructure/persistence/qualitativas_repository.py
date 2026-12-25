"""Repositório SQLite das avaliações qualitativas estruturadas.

Cada avaliação é persistida por ``(ticker, criterio)`` com payload canônico
versionado e projeção de evidências substituída na mesma transação. Decimais
usam texto canônico exato via componente central, sem recálculo na leitura.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime

from flowscope.domain.fundamental.qualitative import (
    AvaliacaoQualitativaIA,
    EvidenciaQualitativa,
)
from flowscope.domain.persistence import FONTE_ALIAS_AVALIACAO_QUALITATIVA
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_instrumento_existente,
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.mapa_mental_codecs import (
    normalizar_ticker,
)
from flowscope.infrastructure.persistence.qualitativas_codecs import (
    QualitativeCodec,
)
from flowscope.infrastructure.persistence.sql import fetch_all


@dataclass(frozen=True)
class LinhaAvaliacaoQualitativa:
    """Linha bruta persistida de uma avaliação qualitativa."""

    id: int
    instrumento_id: int | None
    ticker: str
    criterio: str
    data_referencia: str | None
    modelo: str
    prompt_version: str
    confianca: str | None
    valor_rubrica: str | None
    contraditoria: int
    valido_ate: str | None
    recomendacao: str | None
    hash_conteudo: str
    payload_json: str


class QualitativeEvaluationRepository:
    """Persistência SQLite das avaliações qualitativas e suas evidências."""

    def __init__(
        self: QualitativeEvaluationRepository,
        manager: DatabaseManager,
        *,
        codec: QualitativeCodec | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Recebe o gerenciador central, o codec e o relógio injetável."""
        self._manager = manager
        self._codec = codec or QualitativeCodec()
        self._now = now or (lambda: datetime.now(UTC))

    @property
    def codec(self: QualitativeEvaluationRepository) -> QualitativeCodec:
        """Retorna o codec canônico das avaliações qualitativas."""
        return self._codec

    def salvar(
        self: QualitativeEvaluationRepository,
        ticker: str,
        avaliacao: AvaliacaoQualitativaIA,
    ) -> str:
        """Grava a avaliação na fonte SQLite resolvendo a identidade I1."""
        chave = normalizar_ticker(ticker)
        with self._manager.write_transaction() as conn:
            instrumento_id, _ = resolver_ou_criar_instrumento(
                conn,
                chave,
                fonte=FONTE_ALIAS_AVALIACAO_QUALITATIVA,
                observado_em=self._now().isoformat(),
            )
            return self.gravar_em(
                conn,
                chave,
                avaliacao.criterio,
                avaliacao,
                instrumento_id=instrumento_id,
            )

    def gravar_em(
        self: QualitativeEvaluationRepository,
        conn: sqlite3.Connection,
        ticker: str,
        criterio: str,
        avaliacao: AvaliacaoQualitativaIA,
        *,
        instrumento_id: int | None,
    ) -> str:
        """Grava payload e evidências na transação recebida."""
        chave = normalizar_ticker(ticker)
        if not chave or not str(criterio or "").strip():
            raise PersistenceValidationError(
                "Avaliação qualitativa exige ticker e critério"
            )
        payload = self._codec.serializar(avaliacao)
        digest = self._codec.hash_conteudo(avaliacao)
        existente = self._id_por_chave_em(conn, chave, criterio)
        parametros = self._parametros(avaliacao, payload, digest)
        if existente is None:
            cursor = conn.execute(
                "INSERT INTO avaliacao_qualitativa (instrumento_id, ticker, "
                "criterio, data_referencia, modelo, prompt_version, confianca, "
                "valor_rubrica, contraditoria, valido_ate, recomendacao, "
                "hash_conteudo, payload_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (instrumento_id, chave, criterio, *parametros),
            )
            avaliacao_id = int(cursor.lastrowid)
            resultado = "inserted"
        else:
            avaliacao_id = existente
            conn.execute(
                "UPDATE avaliacao_qualitativa SET instrumento_id = ?, "
                "data_referencia = ?, modelo = ?, prompt_version = ?, "
                "confianca = ?, valor_rubrica = ?, contraditoria = ?, "
                "valido_ate = ?, recomendacao = ?, hash_conteudo = ?, "
                "payload_json = ? WHERE id = ?",
                (instrumento_id, *parametros, avaliacao_id),
            )
            resultado = "updated"
        self._substituir_evidencias_em(conn, avaliacao_id, avaliacao.evidencias)
        return resultado

    def obter_avaliacao(
        self: QualitativeEvaluationRepository, ticker: str, criterio: str
    ) -> AvaliacaoQualitativaIA | None:
        """Retorna a avaliação persistida tolerando ausência ou corrupção."""
        chave = normalizar_ticker(ticker)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT payload_json FROM avaliacao_qualitativa "
                "WHERE ticker = ? AND criterio = ?",
                (chave, criterio),
            ).fetchone()
        if linha is None:
            return None
        return self._codec.decodificar_payload(
            str(linha[0]), ticker=f"{chave}|{criterio}"
        )

    def reconstruir_projecoes(
        self: QualitativeEvaluationRepository, ticker: str | None = None
    ) -> int:
        """Reconstrói as evidências a partir do payload canônico persistido."""
        with self._manager.write_transaction() as conn:
            linhas = self._linhas_payload_em(conn, ticker)
            reconstruidos = 0
            for avaliacao_id, ticker_linha, payload in linhas:
                avaliacao = self._codec.decodificar_payload(
                    str(payload), ticker=str(ticker_linha)
                )
                if avaliacao is None:
                    continue
                self._substituir_evidencias_em(
                    conn, int(avaliacao_id), avaliacao.evidencias
                )
                reconstruidos += 1
            return reconstruidos

    def tickers(self: QualitativeEvaluationRepository) -> list[str]:
        """Lista tickers com avaliação persistida."""
        with self._manager.connection() as conn:
            linhas = fetch_all(
                conn,
                "SELECT DISTINCT ticker FROM avaliacao_qualitativa "
                "ORDER BY ticker",
            )
        return [str(linha[0]) for linha in linhas]

    def identificar(
        self: QualitativeEvaluationRepository, ticker: str
    ) -> int | None:
        """Retorna o instrumento resolvido pelo alias de ticker, se existir."""
        with self._manager.connection() as conn:
            instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
        return instrumento_id

    def contar(self: QualitativeEvaluationRepository) -> int:
        """Retorna o total de avaliações persistidas."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM avaliacao_qualitativa"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def listar_registros(
        self: QualitativeEvaluationRepository,
    ) -> list[LinhaAvaliacaoQualitativa]:
        """Lista linhas brutas para validação de equivalência."""
        with self._manager.connection() as conn:
            linhas = fetch_all(
                conn,
                "SELECT id, instrumento_id, ticker, criterio, data_referencia, "
                "modelo, prompt_version, confianca, valor_rubrica, "
                "contraditoria, valido_ate, recomendacao, hash_conteudo, "
                "payload_json FROM avaliacao_qualitativa "
                "ORDER BY ticker, criterio",
            )
        return [_linha_avaliacao(linha) for linha in linhas]

    def listar_evidencias(
        self: QualitativeEvaluationRepository, avaliacao_id: int
    ) -> tuple[tuple[object, ...], ...]:
        """Lista as evidências projetadas de uma avaliação."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT ordem, id_fonte, fonte, trecho, data "
                "FROM avaliacao_qualitativa_evidencia "
                "WHERE avaliacao_id = ? ORDER BY ordem",
                (avaliacao_id,),
            ).fetchall()
        return tuple(tuple(linha) for linha in linhas)

    def _id_por_chave_em(
        self: QualitativeEvaluationRepository,
        conn: sqlite3.Connection,
        ticker: str,
        criterio: str,
    ) -> int | None:
        """Retorna o id da avaliação existente para ticker/critério."""
        linha = conn.execute(
            "SELECT id FROM avaliacao_qualitativa "
            "WHERE ticker = ? AND criterio = ?",
            (ticker, criterio),
        ).fetchone()
        return int(linha[0]) if linha is not None else None

    def _parametros(
        self: QualitativeEvaluationRepository,
        avaliacao: AvaliacaoQualitativaIA,
        payload: str,
        digest: str,
    ) -> tuple[object, ...]:
        """Monta os parâmetros das colunas tipadas da avaliação."""
        return (
            _iso_data(avaliacao.data_referencia),
            avaliacao.modelo,
            avaliacao.prompt_version,
            self._codec.codificar_decimal("confianca", avaliacao.confianca),
            self._codec.codificar_decimal(
                "valor_rubrica", avaliacao.valor_rubrica
            ),
            1 if avaliacao.contraditoria else 0,
            _iso_data(avaliacao.valido_ate),
            avaliacao.recomendacao,
            digest,
            payload,
        )

    def _substituir_evidencias_em(
        self: QualitativeEvaluationRepository,
        conn: sqlite3.Connection,
        avaliacao_id: int,
        evidencias: tuple[EvidenciaQualitativa, ...],
    ) -> None:
        """Substitui as evidências projetadas na transação recebida."""
        conn.execute(
            "DELETE FROM avaliacao_qualitativa_evidencia WHERE avaliacao_id = ?",
            (avaliacao_id,),
        )
        conn.executemany(
            "INSERT INTO avaliacao_qualitativa_evidencia (avaliacao_id, ordem, "
            "id_fonte, fonte, trecho, data) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    avaliacao_id,
                    ordem,
                    item.id_fonte,
                    item.fonte,
                    item.trecho,
                    _iso_data(item.data),
                )
                for ordem, item in enumerate(evidencias, start=1)
            ],
        )

    def _linhas_payload_em(
        self: QualitativeEvaluationRepository,
        conn: sqlite3.Connection,
        ticker: str | None,
    ) -> list[tuple[object, ...]]:
        """Seleciona avaliação/ticker/payload para reconstrução."""
        if ticker is None:
            return fetch_all(
                conn,
                "SELECT id, ticker, payload_json FROM avaliacao_qualitativa "
                "ORDER BY ticker, criterio",
            )
        return fetch_all(
            conn,
            "SELECT id, ticker, payload_json FROM avaliacao_qualitativa "
            "WHERE ticker = ? ORDER BY criterio",
            (normalizar_ticker(ticker),),
        )


def _iso_data(valor: date | None) -> str | None:
    """Retorna a data opcional em ISO-8601."""
    return valor.isoformat() if valor is not None else None


def _linha_avaliacao(linha: tuple[object, ...]) -> LinhaAvaliacaoQualitativa:
    """Converta a tupla da consulta na linha bruta tipada."""
    return LinhaAvaliacaoQualitativa(
        id=int(linha[0]),
        instrumento_id=int(linha[1]) if linha[1] is not None else None,
        ticker=str(linha[2]),
        criterio=str(linha[3]),
        data_referencia=_opt(linha[4]),
        modelo=str(linha[5]),
        prompt_version=str(linha[6]),
        confianca=_opt(linha[7]),
        valor_rubrica=_opt(linha[8]),
        contraditoria=int(linha[9]),
        valido_ate=_opt(linha[10]),
        recomendacao=_opt(linha[11]),
        hash_conteudo=str(linha[12]),
        payload_json=str(linha[13]),
    )


def _opt(valor: object) -> str | None:
    """Normaliza coluna opcional em texto ou ``None``."""
    return str(valor) if valor is not None else None


__all__ = [
    "LinhaAvaliacaoQualitativa",
    "QualitativeEvaluationRepository",
]
