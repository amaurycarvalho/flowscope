"""Repositório SQLite do mapa mental corrente por ticker.

O payload canônico versionado é a fonte de verdade para round-trip; as
projeções de fontes, elementos, relações, evidências, questões e evolução são
derivadas e substituídas na mesma transação da gravação do payload.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from flowscope.domain.mapa_mental import (
    ElementoMapa,
    Evidencia,
    MapaMental,
    RelacaoMapa,
)
from flowscope.domain.persistence import FONTE_ALIAS_MAPA_MENTAL
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.mapa_mental_codecs import (
    MindMapCodec,
    normalizar_ticker,
)
from flowscope.infrastructure.persistence.sql import fetch_all

_DELETES_PROJECAO = (
    "DELETE FROM mapa_mental_fonte WHERE mapa_id = ?",
    "DELETE FROM mapa_mental_elemento WHERE mapa_id = ?",
    "DELETE FROM mapa_mental_relacao WHERE mapa_id = ?",
    "DELETE FROM mapa_mental_evidencia WHERE mapa_id = ?",
    "DELETE FROM mapa_mental_questao WHERE mapa_id = ?",
    "DELETE FROM mapa_mental_evolucao WHERE mapa_id = ?",
)


@dataclass(frozen=True)
class LinhaMapaMental:
    """Linha bruta persistida do mapa mental para equivalência."""

    id: int
    instrumento_id: int | None
    ticker: str
    schema_version: int
    prompt_version: str
    modelo: str
    criado_em: str
    atualizado_em: str
    hash_conteudo: str
    payload_json: str


class MindMapRepository:
    """Persistência SQLite do mapa mental com projeções transacionais."""

    def __init__(
        self: MindMapRepository,
        manager: DatabaseManager,
        *,
        codec: MindMapCodec | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Recebe o gerenciador central, o codec e o relógio injetável."""
        self._manager = manager
        self._codec = codec or MindMapCodec()
        self._now = now or (lambda: datetime.now(UTC))

    @property
    def codec(self: MindMapRepository) -> MindMapCodec:
        """Retorna o codec canônico do mapa mental."""
        return self._codec

    def salvar(self: MindMapRepository, mapa: MapaMental) -> None:
        """Grava payload e projeções na fonte SQLite resolvendo a identidade I1."""
        mapa_norm = self._codec.normalizar_mapa(mapa)
        with self._manager.write_transaction() as conn:
            instrumento_id, _ = resolver_ou_criar_instrumento(
                conn,
                mapa_norm.ticker,
                fonte=FONTE_ALIAS_MAPA_MENTAL,
                observado_em=self._now().isoformat(),
            )
            self.gravar_em(conn, mapa_norm, instrumento_id=instrumento_id)

    def gravar_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa: MapaMental,
        *,
        instrumento_id: int | None,
    ) -> str:
        """Grava o mapa na transação recebida e devolve inserted/updated."""
        mapa_norm = self._codec.normalizar_mapa(mapa)
        payload = self._codec.serializar(mapa_norm)
        digest = self._codec.hash_conteudo(mapa_norm)
        existente = self._id_por_ticker_em(conn, mapa_norm.ticker)
        if existente is None:
            mapa_id, resultado = self._inserir_payload_em(
                conn, mapa_norm, payload, digest, instrumento_id
            )
        else:
            mapa_id = existente
            self._atualizar_payload_em(
                conn, mapa_id, mapa_norm, payload, digest, instrumento_id
            )
            resultado = "updated"
        self._substituir_projecoes_em(conn, mapa_id, mapa_norm)
        return resultado

    def obter(self: MindMapRepository, ticker: str) -> MapaMental | None:
        """Lê o mapa do ticker tolerando ausência ou payload corrompido."""
        normalizado = normalizar_ticker(ticker)
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT payload_json FROM mapa_mental WHERE ticker = ?",
                (normalizado,),
            ).fetchone()
        if linha is None:
            return None
        return self._codec.decodificar(str(linha[0]), ticker=normalizado)

    def tickers(self: MindMapRepository) -> list[str]:
        """Lista tickers com mapa válido na fonte SQLite."""
        with self._manager.connection() as conn:
            linhas = fetch_all(
                conn, "SELECT ticker, payload_json FROM mapa_mental ORDER BY ticker"
            )
        return [
            normalizar_ticker(str(ticker))
            for ticker, payload in linhas
            if self._codec.decodificar(str(payload), ticker=str(ticker))
            is not None
        ]

    def tokens_estado(self: MindMapRepository) -> list[tuple[str, str]]:
        """Retorna tokens determinísticos ``(ticker, hash_conteudo)``."""
        with self._manager.connection() as conn:
            linhas = fetch_all(
                conn,
                "SELECT ticker, hash_conteudo FROM mapa_mental ORDER BY ticker",
            )
        return [
            (normalizar_ticker(str(ticker)), str(digest))
            for ticker, digest in linhas
        ]

    def paths(self: MindMapRepository) -> list[Path]:
        """Não há arquivos de mapa na fonte SQLite."""
        return []

    def caminho(self: MindMapRepository, ticker: str) -> Path:
        """Retorna um caminho lógico sintético, sem tocar o legado."""
        return Path("<sqlite>") / f"{normalizar_ticker(ticker)}.json"

    def reconstruir_projecoes(
        self: MindMapRepository, ticker: str | None = None
    ) -> int:
        """Reconstrói as projeções a partir do payload canônico persistido."""
        with self._manager.write_transaction() as conn:
            linhas = self._linhas_payload_em(conn, ticker)
            reconstruidos = 0
            for mapa_id, ticker_linha, payload in linhas:
                mapa = self._codec.decodificar(
                    str(payload), ticker=str(ticker_linha)
                )
                if mapa is None:
                    continue
                self._substituir_projecoes_em(conn, int(mapa_id), mapa)
                reconstruidos += 1
            return reconstruidos

    def listar_mapas_brutos(self: MindMapRepository) -> list[LinhaMapaMental]:
        """Lista linhas brutas do mapa para validação de equivalência."""
        with self._manager.connection() as conn:
            linhas = fetch_all(
                conn,
                "SELECT id, instrumento_id, ticker, schema_version, "
                "prompt_version, modelo, criado_em, atualizado_em, "
                "hash_conteudo, payload_json FROM mapa_mental ORDER BY ticker",
            )
        return [_linha_mapa(linha) for linha in linhas]

    def listar_projecoes(
        self: MindMapRepository, mapa_id: int
    ) -> dict[str, tuple[tuple[object, ...], ...]]:
        """Lista as projeções brutas de um mapa por tabela."""
        with self._manager.connection() as conn:
            return {
                "fontes": _tuplas(
                    conn.execute(
                        "SELECT chave, tipo, titulo, caminho, data, hash, "
                        "processado_em FROM mapa_mental_fonte WHERE mapa_id = ? "
                        "ORDER BY chave",
                        (mapa_id,),
                    ).fetchall()
                ),
                "elementos": _tuplas(
                    conn.execute(
                        "SELECT elemento_id, grupo, subgrupo, titulo, texto, "
                        "classificacao, confianca, materialidade, horizonte, "
                        "atualizado_em FROM mapa_mental_elemento "
                        "WHERE mapa_id = ? ORDER BY elemento_id",
                        (mapa_id,),
                    ).fetchall()
                ),
                "relacoes": _tuplas(
                    conn.execute(
                        "SELECT relacao_id, origem_id, destino_id, tipo, "
                        "sentido, descricao, certeza FROM mapa_mental_relacao "
                        "WHERE mapa_id = ? ORDER BY relacao_id",
                        (mapa_id,),
                    ).fetchall()
                ),
                "evidencias": _tuplas(
                    conn.execute(
                        "SELECT contexto_tipo, contexto_id, ordem, id_fonte, "
                        "tipo_fonte, titulo, caminho_ou_url, data, trecho, "
                        "documento_id FROM mapa_mental_evidencia "
                        "WHERE mapa_id = ? ORDER BY contexto_tipo, "
                        "contexto_id, ordem",
                        (mapa_id,),
                    ).fetchall()
                ),
                "questoes": _tuplas(
                    conn.execute(
                        "SELECT ordem, texto FROM mapa_mental_questao "
                        "WHERE mapa_id = ? ORDER BY ordem",
                        (mapa_id,),
                    ).fetchall()
                ),
                "evolucao": _tuplas(
                    conn.execute(
                        "SELECT ordem, data, elemento_id, "
                        "interpretacao_anterior, nova_evidencia, motivo "
                        "FROM mapa_mental_evolucao WHERE mapa_id = ? "
                        "ORDER BY ordem",
                        (mapa_id,),
                    ).fetchall()
                ),
            }

    def documento_id_esperado(
        self: MindMapRepository, ticker: str, evidencia: Evidencia
    ) -> int | None:
        """Resolve o documento persistido esperado para uma evidência."""
        with self._manager.connection() as conn:
            return _resolver_documento_id_em(conn, ticker, evidencia)

    def _id_por_ticker_em(
        self: MindMapRepository, conn: sqlite3.Connection, ticker: str
    ) -> int | None:
        """Retorna o id do mapa existente para o ticker."""
        linha = conn.execute(
            "SELECT id FROM mapa_mental WHERE ticker = ?", (ticker,)
        ).fetchone()
        return int(linha[0]) if linha is not None else None

    def _inserir_payload_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa: MapaMental,
        payload: str,
        digest: str,
        instrumento_id: int | None,
    ) -> tuple[int, str]:
        """Insere a linha corrente do mapa e devolve id/resultado."""
        cursor = conn.execute(
            "INSERT INTO mapa_mental (instrumento_id, ticker, schema_version, "
            "prompt_version, modelo, criado_em, atualizado_em, hash_conteudo, "
            "payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                instrumento_id,
                mapa.ticker,
                mapa.schema_version,
                mapa.prompt_version,
                mapa.modelo,
                mapa.criado_em,
                mapa.atualizado_em,
                digest,
                payload,
            ),
        )
        return int(cursor.lastrowid), "inserted"

    def _atualizar_payload_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
        payload: str,
        digest: str,
        instrumento_id: int | None,
    ) -> None:
        """Atualiza a linha corrente do mapa preservando o id."""
        conn.execute(
            "UPDATE mapa_mental SET instrumento_id = ?, schema_version = ?, "
            "prompt_version = ?, modelo = ?, criado_em = ?, atualizado_em = ?, "
            "hash_conteudo = ?, payload_json = ? WHERE id = ?",
            (
                instrumento_id,
                mapa.schema_version,
                mapa.prompt_version,
                mapa.modelo,
                mapa.criado_em,
                mapa.atualizado_em,
                digest,
                payload,
                mapa_id,
            ),
        )

    def _linhas_payload_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        ticker: str | None,
    ) -> list[tuple[object, ...]]:
        """Seleciona mapa_id/ticker/payload para reconstrução."""
        if ticker is None:
            return fetch_all(
                conn,
                "SELECT id, ticker, payload_json FROM mapa_mental ORDER BY ticker",
            )
        return fetch_all(
            conn,
            "SELECT id, ticker, payload_json FROM mapa_mental WHERE ticker = ?",
            (normalizar_ticker(ticker),),
        )

    def _substituir_projecoes_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Remove e reconstrói todas as projeções do mapa na transação."""
        for comando in _DELETES_PROJECAO:
            conn.execute(comando, (mapa_id,))
        self._inserir_fontes_em(conn, mapa_id, mapa)
        self._inserir_elementos_em(conn, mapa_id, mapa)
        self._inserir_relacoes_em(conn, mapa_id, mapa)
        self._inserir_evidencias_em(conn, mapa_id, mapa)
        self._inserir_questoes_em(conn, mapa_id, mapa)
        self._inserir_evolucao_em(conn, mapa_id, mapa)

    def _inserir_fontes_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta as fontes processadas do mapa."""
        conn.executemany(
            "INSERT INTO mapa_mental_fonte (mapa_id, chave, tipo, titulo, "
            "caminho, data, hash, processado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    mapa_id,
                    fonte.chave,
                    fonte.tipo,
                    fonte.titulo,
                    fonte.caminho,
                    fonte.data,
                    fonte.hash,
                    fonte.processado_em,
                )
                for fonte in mapa.fontes
            ],
        )

    def _inserir_elementos_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta os elementos do mapa com confiança REAL aproximada."""
        conn.executemany(
            "INSERT INTO mapa_mental_elemento (mapa_id, elemento_id, grupo, "
            "subgrupo, titulo, texto, classificacao, confianca, "
            "materialidade, horizonte, atualizado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                _parametros_elemento(mapa_id, elemento, self._codec)
                for elemento in mapa.elementos
            ],
        )

    def _inserir_relacoes_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta as relações entre elementos do mapa."""
        conn.executemany(
            "INSERT INTO mapa_mental_relacao (mapa_id, relacao_id, origem_id, "
            "destino_id, tipo, sentido, descricao, certeza) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                _parametros_relacao(mapa_id, relacao)
                for relacao in mapa.relacoes
            ],
        )

    def _inserir_evidencias_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta evidências de elementos e relações com vínculo resolvido."""
        for elemento in mapa.elementos:
            self._inserir_evidencias_contexto_em(
                conn,
                mapa_id,
                mapa.ticker,
                "elemento",
                elemento.id,
                elemento.evidencias,
            )
        for relacao in mapa.relacoes:
            self._inserir_evidencias_contexto_em(
                conn,
                mapa_id,
                mapa.ticker,
                "relacao",
                relacao.id,
                relacao.evidencias,
            )

    def _inserir_evidencias_contexto_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        ticker: str,
        contexto_tipo: str,
        contexto_id: str,
        evidencias: tuple[Evidencia, ...],
    ) -> None:
        """Projeta as evidências de um contexto preservando a referência bruta."""
        for ordem, evidencia in enumerate(evidencias, start=1):
            documento_id = _resolver_documento_id_em(
                conn, ticker, evidencia
            )
            conn.execute(
                "INSERT INTO mapa_mental_evidencia (mapa_id, contexto_tipo, "
                "contexto_id, ordem, id_fonte, tipo_fonte, titulo, "
                "caminho_ou_url, data, trecho, documento_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    mapa_id,
                    contexto_tipo,
                    contexto_id,
                    ordem,
                    evidencia.id_fonte,
                    evidencia.tipo_fonte,
                    evidencia.titulo,
                    evidencia.caminho_ou_url,
                    evidencia.data,
                    evidencia.trecho,
                    documento_id,
                ),
            )

    def _inserir_questoes_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta as questões em aberto do mapa."""
        conn.executemany(
            "INSERT INTO mapa_mental_questao (mapa_id, ordem, texto) "
            "VALUES (?, ?, ?)",
            [
                (mapa_id, ordem, texto)
                for ordem, texto in enumerate(mapa.questoes_abertas, start=1)
            ],
        )

    def _inserir_evolucao_em(
        self: MindMapRepository,
        conn: sqlite3.Connection,
        mapa_id: int,
        mapa: MapaMental,
    ) -> None:
        """Projeta o histórico de evolução do mapa."""
        conn.executemany(
            "INSERT INTO mapa_mental_evolucao (mapa_id, ordem, data, "
            "elemento_id, interpretacao_anterior, nova_evidencia, motivo) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    mapa_id,
                    ordem,
                    item.data,
                    item.elemento_id,
                    item.interpretacao_anterior,
                    item.nova_evidencia,
                    item.motivo,
                )
                for ordem, item in enumerate(mapa.evolucao, start=1)
            ],
        )


def _resolver_documento_id_em(
    conn: sqlite3.Connection, ticker: str, evidencia: Evidencia
) -> int | None:
    """Resolve documento existente pela chave/caminho, sem inventar vínculo."""
    candidatos = [
        valor.strip()
        for valor in (evidencia.caminho_ou_url, evidencia.id_fonte)
        if isinstance(valor, str) and valor.strip()
    ]
    if not candidatos:
        return None
    placeholders = ", ".join("?" for _ in candidatos)
    escopo = f"documentos:{normalizar_ticker(ticker)}"
    linha = conn.execute(
        "SELECT id FROM documento WHERE chave_estavel IN "
        f"({placeholders}) ORDER BY CASE WHEN escopo = ? THEN 0 ELSE 1 END, "
        "id LIMIT 1",
        (*candidatos, escopo),
    ).fetchone()
    return int(linha[0]) if linha is not None else None


def _parametros_elemento(
    mapa_id: int, elemento: ElementoMapa, codec: MindMapCodec
) -> tuple[object, ...]:
    """Monta os parâmetros projetados de um elemento do mapa."""
    return (
        mapa_id,
        elemento.id,
        elemento.grupo.value,
        elemento.subgrupo,
        elemento.titulo,
        elemento.texto,
        elemento.classificacao.value,
        codec.codificar_confianca(elemento.confianca),
        elemento.materialidade.value,
        elemento.horizonte.value,
        elemento.atualizado_em,
    )


def _parametros_relacao(
    mapa_id: int, relacao: RelacaoMapa
) -> tuple[object, ...]:
    """Monta os parâmetros projetados de uma relação do mapa."""
    return (
        mapa_id,
        relacao.id,
        relacao.origem_id,
        relacao.destino_id,
        relacao.tipo.value,
        relacao.sentido,
        relacao.descricao,
        relacao.certeza.value,
    )


def _linha_mapa(linha: tuple[object, ...]) -> LinhaMapaMental:
    """Converta a tupla da consulta na linha bruta tipada."""
    return LinhaMapaMental(
        id=int(linha[0]),
        instrumento_id=(
            int(linha[1]) if linha[1] is not None else None
        ),
        ticker=str(linha[2]),
        schema_version=int(linha[3]),
        prompt_version=str(linha[4]),
        modelo=str(linha[5]),
        criado_em=str(linha[6]),
        atualizado_em=str(linha[7]),
        hash_conteudo=str(linha[8]),
        payload_json=str(linha[9]),
    )


def _tuplas(
    linhas: list[tuple[object, ...]] | list[sqlite3.Row],
) -> tuple[tuple[object, ...], ...]:
    """Converta linhas de projeção em tuplas imutáveis."""
    return tuple(tuple(linha) for linha in linhas)


__all__ = [
    "LinhaMapaMental",
    "MindMapRepository",
]
