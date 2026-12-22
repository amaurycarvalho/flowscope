"""Repositório SQLite do snapshot corrente de direitos e obrigações.

Cumpre a porta ``TitulosRepository`` com cabeçalho tipado e payload completo,
substituindo o snapshot do instrumento atomicamente e sem histórico automático.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from flowscope.domain.persistence import FONTE_ALIAS_DIREITOS_OBRIGACOES
from flowscope.domain.renda_fixa import CarteiraTitulos
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_instrumento_existente,
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.renda_fixa_codecs import (
    carteira_de_payload,
    carteira_para_json,
)
from flowscope.infrastructure.persistence.renda_fixa_decimals import rights_codec

_SQL_UPSERT = (
    "INSERT INTO direitos_obrigacoes_snapshot "
    "(instrumento_id, parser_version, data_referencia, adquirido_em, "
    "assinatura, cnpj, tipo_ativo, payload_json, atualizado_em) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ON CONFLICT(instrumento_id) DO UPDATE SET "
    "parser_version = excluded.parser_version, "
    "data_referencia = excluded.data_referencia, "
    "adquirido_em = excluded.adquirido_em, "
    "assinatura = excluded.assinatura, "
    "cnpj = excluded.cnpj, "
    "tipo_ativo = excluded.tipo_ativo, "
    "payload_json = excluded.payload_json, "
    "atualizado_em = excluded.atualizado_em"
)
_COLUNAS_CABECALHO = (
    "parser_version",
    "data_referencia",
    "adquirido_em",
    "assinatura",
    "cnpj",
    "tipo_ativo",
)


@dataclass(frozen=True)
class LinhaSnapshotDireitos:
    """Linha bruta persistida do snapshot de direitos/obrigações."""

    instrumento_id: int
    cabecalho: dict[str, object]
    payload_json: str


class TitulosSQLiteRepository:
    """Implementação SQLite da porta de snapshots de direitos/obrigações."""

    def __init__(
        self: TitulosSQLiteRepository,
        manager: DatabaseManager,
        *,
        codec: DecimalCodec | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Recebe o gerenciador central, codec decimal e relógio."""
        self._manager = manager
        self._codec = codec or rights_codec()
        self._now = now or (lambda: datetime.now(UTC))

    def ler(
        self: TitulosSQLiteRepository, ticker: str
    ) -> CarteiraTitulos | None:
        """Lê o snapshot corrente do ticker, ou ``None`` quando ausente/inválido."""
        instrumento_id = self.resolver_instrumento(ticker)
        if instrumento_id is None:
            return None
        payload = self._payload_do_instrumento(instrumento_id)
        if payload is None:
            return None
        try:
            return carteira_de_payload(payload, self._codec)
        except (
            PersistenceValidationError,
            PersistenceDecimalError,
            ValueError,
            TypeError,
            KeyError,
        ):
            return None

    def gravar(
        self: TitulosSQLiteRepository, carteira: CarteiraTitulos
    ) -> None:
        """Grava o snapshot do instrumento, substituindo o anterior."""
        with self._manager.write_transaction() as conn:
            instrumento_id, _ = resolver_ou_criar_instrumento(
                conn,
                carteira.ticker,
                fonte=FONTE_ALIAS_DIREITOS_OBRIGACOES,
                observado_em=self._now().isoformat(),
            )
            self.gravar_snapshot_em(conn, instrumento_id, carteira)

    def gravar_snapshot_em(
        self: TitulosSQLiteRepository,
        connection: sqlite3.Connection,
        instrumento_id: int,
        carteira: CarteiraTitulos,
    ) -> str:
        """Grava o snapshot na transação recebida e devolve o desfecho."""
        existente = connection.execute(
            "SELECT 1 FROM direitos_obrigacoes_snapshot "
            "WHERE instrumento_id = ?",
            (instrumento_id,),
        ).fetchone()
        parametros = (
            instrumento_id,
            carteira.parser_version,
            (
                carteira.data_referencia.isoformat()
                if carteira.data_referencia is not None
                else None
            ),
            carteira.adquirido_em,
            carteira.assinatura,
            carteira.cnpj,
            carteira.tipo_ativo,
            carteira_para_json(carteira, self._codec),
            self._now().isoformat(),
        )
        connection.execute(_SQL_UPSERT, parametros)
        return "updated" if existente is not None else "inserted"

    def resolver_instrumento(
        self: TitulosSQLiteRepository, ticker: str
    ) -> int | None:
        """Resolve o instrumento existente pelo ticker, sem criar identidade."""
        with self._manager.connection() as conn:
            instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
        return instrumento_id

    def contar_snapshots(self: TitulosSQLiteRepository) -> int:
        """Retorna o total de snapshots correntes persistidos."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM direitos_obrigacoes_snapshot"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def listar_snapshots(
        self: TitulosSQLiteRepository,
    ) -> list[LinhaSnapshotDireitos]:
        """Lista todas as linhas persistidas para validação de equivalência."""
        colunas = ", ".join(_COLUNAS_CABECALHO)
        with self._manager.connection() as conn:
            linhas = conn.execute(
                f"SELECT instrumento_id, {colunas}, payload_json "
                "FROM direitos_obrigacoes_snapshot ORDER BY instrumento_id"
            ).fetchall()
        return [
            LinhaSnapshotDireitos(
                instrumento_id=int(linha[0]),
                cabecalho={
                    coluna: linha[1 + indice]
                    for indice, coluna in enumerate(_COLUNAS_CABECALHO)
                },
                payload_json=str(linha[-1]),
            )
            for linha in linhas
        ]

    def obter_linha_por_instrumento(
        self: TitulosSQLiteRepository, instrumento_id: int
    ) -> LinhaSnapshotDireitos | None:
        """Retorna a linha bruta do snapshot de um instrumento."""
        colunas = ", ".join(_COLUNAS_CABECALHO)
        with self._manager.connection() as conn:
            linha = conn.execute(
                f"SELECT instrumento_id, {colunas}, payload_json "
                "FROM direitos_obrigacoes_snapshot WHERE instrumento_id = ?",
                (instrumento_id,),
            ).fetchone()
        if linha is None:
            return None
        return LinhaSnapshotDireitos(
            instrumento_id=int(linha[0]),
            cabecalho={
                coluna: linha[1 + indice]
                for indice, coluna in enumerate(_COLUNAS_CABECALHO)
            },
            payload_json=str(linha[-1]),
        )

    def _payload_do_instrumento(
        self: TitulosSQLiteRepository, instrumento_id: int
    ) -> str | None:
        """Obtém o payload JSON do snapshot de um instrumento."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT payload_json FROM direitos_obrigacoes_snapshot "
                "WHERE instrumento_id = ?",
                (instrumento_id,),
            ).fetchone()
        return str(linha[0]) if linha is not None else None


__all__ = ["LinhaSnapshotDireitos", "TitulosSQLiteRepository"]
