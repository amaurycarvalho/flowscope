"""Repositório SQLite append-only dos resultados e snapshots analíticos."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime

from flowscope.application.analytics_ports import (
    ORIGEM_CALCULO,
    RegistroResultado,
    SnapshotAnalitico,
)
from flowscope.domain.persistence import FONTE_ALIAS_MOTORES_ANALITICOS
from flowscope.infrastructure.persistence.analytics_codecs import (
    AnalyticsCodec,
    ResultadoAdapter,
)
from flowscope.infrastructure.persistence.analytics_repository_queries import (
    AnalyticsQueryMixin,
)
from flowscope.infrastructure.persistence.analytics_repository_rows import (
    ERROS_DECODE,
    SELECT_RESULTADO,
    LinhaAnalitica,
    datetime_de,
    iso_data,
    iso_datetime,
    linha_bruta,
)
from flowscope.infrastructure.persistence.analytics_snapshot_codec import (
    hash_snapshot,
    payload_snapshot_json,
    snapshot_com_hash,
    snapshot_de_payload,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.sql import fetch_all


class AnalyticsRepository(AnalyticsQueryMixin):
    """Implementação SQLite das portas de resultados e snapshots analíticos."""

    def __init__(
        self: AnalyticsRepository,
        manager: DatabaseManager,
        *,
        codec: AnalyticsCodec | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Recebe o gerenciador central, o codec e o relógio injetável."""
        self._manager = manager
        self._codec = codec or AnalyticsCodec()
        self._now = now or (lambda: datetime.now(UTC))

    @property
    def codec(self: AnalyticsRepository) -> AnalyticsCodec:
        """Retorna o codec analítico central do repositório."""
        return self._codec

    def anexar(self: AnalyticsRepository, registro: RegistroResultado) -> int:
        """Anexa uma execução ao histórico, sem sobrescrever linhas anteriores."""
        with self._manager.write_transaction() as conn:
            instrumento_id, _ = resolver_ou_criar_instrumento(
                conn,
                registro.ticker,
                fonte=FONTE_ALIAS_MOTORES_ANALITICOS,
                observado_em=self._now().isoformat(),
            )
            return self.anexar_registro_em(
                conn, registro, instrumento_id=instrumento_id
            )

    def anexar_registro_em(
        self: AnalyticsRepository,
        conn: sqlite3.Connection,
        registro: RegistroResultado,
        *,
        instrumento_id: int,
    ) -> int:
        """Anexa o registro na transação recebida, sem abrir nova conexão."""
        parametros = self._parametros_insercao(registro, instrumento_id)
        cursor = conn.execute(
            "INSERT INTO analise_resultado ("
            "instrumento_id, ticker_observado, tipo_analise, perfil, "
            "versao_algoritmo, data_referencia, fingerprint_entradas, "
            "status, schema_version, origem, preco_referencia, payload_json, "
            "executado_em, created_at, snapshot_hash"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            parametros,
        )
        return int(cursor.lastrowid)

    def _parametros_insercao(
        self: AnalyticsRepository,
        registro: RegistroResultado,
        instrumento_id: int,
    ) -> tuple[object, ...]:
        """Monta e valida os parâmetros de uma nova linha de resultado."""
        adapter = self._codec.adapter_de(registro.resultado)
        payload = self._payload_do_registro(registro, adapter)
        meta = adapter.metadados(registro.resultado)
        preco = (
            registro.preco_referencia
            if registro.preco_referencia is not None
            else meta.preco_referencia
        )
        self._codec.validar_resultado(registro.resultado)
        criado_em = registro.created_at or self._now()
        executado_em = registro.executado_em or meta.executado_em
        return (
            instrumento_id,
            registro.ticker.strip().upper(),
            registro.tipo_analise or meta.tipo_analise,
            registro.perfil or meta.perfil,
            registro.versao_algoritmo or meta.versao_algoritmo,
            iso_data(registro.data_referencia),
            registro.fingerprint_entradas,
            registro.status,
            registro.schema_version or meta.schema_version,
            registro.origem or ORIGEM_CALCULO,
            self._codec.codificar_preco(preco),
            payload,
            iso_datetime(executado_em),
            criado_em.isoformat(),
            registro.snapshot_hash,
        )

    def listar_linhas(self: AnalyticsRepository) -> list[LinhaAnalitica]:
        """Lista todas as linhas brutas para validação de equivalência."""
        with self._manager.connection() as conn:
            linhas = fetch_all(conn, f"{SELECT_RESULTADO} ORDER BY id ASC")
        return [linha_bruta(linha) for linha in linhas]

    def contar_resultados(self: AnalyticsRepository) -> int:
        """Retorna o total de resultados persistidos."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM analise_resultado"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def registrar_snapshot(
        self: AnalyticsRepository, snapshot: SnapshotAnalitico
    ) -> str:
        """Grava snapshot imutável de forma idempotente pelo hash."""
        completo = snapshot_com_hash(snapshot)
        payload_json = payload_snapshot_json(completo.payload)
        criado_em = (completo.criado_em or self._now()).isoformat()
        with self._manager.write_transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO snapshot_analitico "
                "(hash, tipo, schema_version, payload_json, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    completo.hash,
                    completo.tipo,
                    completo.schema_version,
                    payload_json,
                    criado_em,
                ),
            )
        return completo.hash

    def obter_snapshot(
        self: AnalyticsRepository, hash_snapshot_valor: str
    ) -> SnapshotAnalitico | None:
        """Retorna o snapshot pelo hash, tolerando payload corrompido."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT hash, tipo, schema_version, payload_json, criado_em "
                "FROM snapshot_analitico WHERE hash = ?",
                (hash_snapshot_valor,),
            ).fetchone()
        if linha is None:
            return None
        try:
            snapshot = snapshot_de_payload(
                str(linha[3]),
                tipo=str(linha[1]),
                schema_version=str(linha[2]),
                hash_snapshot=str(linha[0]),
                criado_em=datetime_de(linha[4]),
            )
            esperado = hash_snapshot(
                snapshot.tipo, snapshot.schema_version, snapshot.payload
            )
        except ERROS_DECODE:
            return None
        if esperado != str(linha[0]):
            return None
        return snapshot

    def contar_snapshots(self: AnalyticsRepository) -> int:
        """Retorna o total de snapshots analíticos persistidos."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM snapshot_analitico"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def _payload_do_registro(
        self: AnalyticsRepository,
        registro: RegistroResultado,
        adapter: ResultadoAdapter,
    ) -> str:
        """Obtém e valida o payload versionado do registro."""
        if registro.payload_json is not None:
            try:
                adapter.decodificar(registro.payload_json)
            except ERROS_DECODE as exc:
                raise PersistenceValidationError(
                    f"Payload analítico inválido: {exc}"
                ) from exc
            return registro.payload_json
        return self._codec.serializar_resultado(registro.resultado)


__all__ = ["AnalyticsRepository", "LinhaAnalitica"]
