"""Repositório SQLite da porta ``FundamentalHistoryStore``.

Persiste a observação derivada por ``(instrumento_id, data)`` com projeção
tipada e payload versionado, mantendo o contrato de leitura/escrita do store
legado: versão atual e janela de 365 dias no read-through, consultas
históricas tolerantes na mesma janela, imutabilidade/parcialidade/bypass e
arquivamento sem expurgo automático.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from flowscope.application.fundamental_ports import (
    SCHEMA_VERSION_FUNDAMENTOS,
    ObservacaoArmazenada,
    ObservacaoFundamental,
)
from flowscope.domain.fii import AnaliseFundamental
from flowscope.domain.persistence import FONTE_ALIAS_FUNDAMENTOS
from flowscope.infrastructure.b3.bdr import constants as bdr_constants
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_codecs import (
    RegistroFundamental,
    colunas_de_registro,
    payload_json_de_registro,
    registro_de_analise,
    registro_de_payload,
    versao_bdr_valida,
)
from flowscope.infrastructure.persistence.fundamental_dates import (
    consultar_datas_validas,
    consultar_metadados,
)
from flowscope.infrastructure.persistence.fundamental_decimals import (
    FUNDAMENTAL_PROJECTION_FIELDS,
    fundamental_codec,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    normalizar_ticker,
    resolver_instrumento_existente,
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.sql import execute as execute_sql

_COLUNAS_OBSERVACAO: tuple[str, ...] = (
    "data_referencia",
    "schema_version",
    "completa",
    "parser_version",
    "fetched_at",
    "tipo_ativo",
    "sub_tipo",
    "fonte_classificacao",
    *FUNDAMENTAL_PROJECTION_FIELDS,
)
_SQL_UPSERT = (
    "INSERT INTO fundamento_observacao "
    f"(instrumento_id, data, {', '.join(_COLUNAS_OBSERVACAO)}, payload_json) "
    f"VALUES ({', '.join('?' for _ in range(len(_COLUNAS_OBSERVACAO) + 3))}) "
    "ON CONFLICT(instrumento_id, data) DO UPDATE SET "
    + ", ".join(
        f"{coluna} = excluded.{coluna}" for coluna in _COLUNAS_OBSERVACAO
    )
    + ", payload_json = excluded.payload_json"
)


@dataclass(frozen=True)
class LinhaFundamental:
    """Linha bruta persistida de uma observação fundamental."""

    instrumento_id: int
    data: str
    colunas: dict[str, object]
    payload_json: str


class FundamentalHistoryRepository:
    """Implementação SQLite da porta de histórico fundamentalista."""

    def __init__(
        self: FundamentalHistoryRepository,
        manager: DatabaseManager,
        *,
        codec: DecimalCodec | None = None,
        schema_version: int = SCHEMA_VERSION_FUNDAMENTOS,
        now: Callable[[], datetime] | None = None,
        retention_days: int = 365,
        bdr_parser_version: str | None = None,
    ) -> None:
        """Recebe o gerenciador central, codec e política de leitura."""
        self._manager = manager
        self._codec = codec or fundamental_codec()
        self._schema_version = schema_version
        self._now = now or (lambda: datetime.now(UTC))
        self._retention = timedelta(days=retention_days)
        self._bdr_parser_version = (
            bdr_parser_version or bdr_constants.PARSER_VERSION
        )

    @property
    def codec(self: FundamentalHistoryRepository) -> DecimalCodec:
        """Retorna o codec decimal central usado pelo repositório."""
        return self._codec

    def obter(
        self: FundamentalHistoryRepository, ticker: str, data: date
    ) -> AnaliseFundamental | None:
        """Retorna a observação da data na versão atual e janela de 365 dias."""
        armazenada = self.obter_com_metadados(ticker, data)
        return armazenada.analise if armazenada is not None else None

    def obter_com_metadados(
        self: FundamentalHistoryRepository, ticker: str, data: date
    ) -> ObservacaoArmazenada | None:
        """Retorna a observação com frescor, completude e versão do schema."""
        return consultar_metadados(
            self._manager,
            ticker,
            data,
            schema_version=self._schema_version,
            retention=self._retention,
            now=self._now,
            bdr_parser_version=self._bdr_parser_version,
            decodificar=self._decodificar,
        )

    def datas_com_cache_valido(
        self: FundamentalHistoryRepository, tickers: Sequence[str]
    ) -> list[date]:
        """Lista datas com cache válido para todos os tickers informados."""
        return consultar_datas_validas(
            self._manager,
            tickers,
            schema_version=self._schema_version,
            retention=self._retention,
            now=self._now,
            bdr_parser_version=self._bdr_parser_version,
            decodificar=self._decodificar,
        )

    def historico(
        self: FundamentalHistoryRepository,
        ticker: str,
        inicio: date,
        fim: date,
    ) -> list[ObservacaoFundamental]:
        """Retorna as observações do intervalo, tolerando versões antigas."""
        instrumento_id = self.resolver_instrumento(ticker)
        if instrumento_id is None:
            return []
        limite = self._limite()
        inicio_efetivo = max(limite, inicio)
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT data, payload_json FROM fundamento_observacao "
                "WHERE instrumento_id = ? AND data >= ? AND data <= ? "
                "ORDER BY data",
                (
                    instrumento_id,
                    inicio_efetivo.isoformat(),
                    fim.isoformat(),
                ),
            ).fetchall()
        return self._observacoes_das_linhas(ticker, linhas)

    def datas(
        self: FundamentalHistoryRepository, ticker: str
    ) -> list[date]:
        """Retorna as datas com observação retida, em ordem crescente."""
        instrumento_id = self.resolver_instrumento(ticker)
        if instrumento_id is None:
            return []
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT data, payload_json FROM fundamento_observacao "
                "WHERE instrumento_id = ? AND data >= ? ORDER BY data",
                (instrumento_id, self._limite().isoformat()),
            ).fetchall()
        datas: list[date] = []
        for linha in linhas:
            momento = _data_de(linha[0])
            if momento is None:
                continue
            if self._decodificar(str(linha[1]), ticker, momento) is None:
                continue
            datas.append(momento)
        return datas

    def obter_em_ou_antes(
        self: FundamentalHistoryRepository, ticker: str, data: date
    ) -> AnaliseFundamental | None:
        """Retorna a observação de ``data`` ou a mais recente anterior."""
        anteriores = [momento for momento in self.datas(ticker) if momento <= data]
        if not anteriores:
            return None
        return self.obter(ticker, anteriores[-1])

    def registrar(
        self: FundamentalHistoryRepository,
        ticker: str,
        data: date,
        analise: AnaliseFundamental,
        *,
        force: bool = False,
    ) -> None:
        """Registra a observação respeitando falha, parcialidade e imutabilidade."""
        if analise.erro is not None:
            return
        registro = registro_de_analise(
            ticker,
            data,
            analise,
            schema_version=self._schema_version,
            now=self._now,
            bdr_parser_version=self._bdr_parser_version,
        )
        with self._manager.write_transaction() as conn:
            instrumento_id, _ = resolver_ou_criar_instrumento(
                conn,
                ticker,
                fonte=FONTE_ALIAS_FUNDAMENTOS,
                observado_em=self._now().isoformat(),
            )
            self.gravar_registro_em(
                conn, instrumento_id, registro, force=force
            )

    def gravar_registro_em(
        self: FundamentalHistoryRepository,
        connection: sqlite3.Connection,
        instrumento_id: int,
        registro: RegistroFundamental,
        *,
        force: bool = False,
    ) -> str:
        """Grava um registro na transação recebida e devolve o desfecho."""
        existente = connection.execute(
            "SELECT schema_version, completa, parser_version, payload_json "
            "FROM fundamento_observacao WHERE instrumento_id = ? AND data = ?",
            (instrumento_id, registro.data.isoformat()),
        ).fetchone()
        if existente is not None and not force and self._imutavel(
            existente, registro.ticker, registro.data
        ):
            return "ignored"
        colunas = colunas_de_registro(registro, self._codec)
        parametros: list[object] = [
            instrumento_id,
            registro.data.isoformat(),
            *[colunas[coluna] for coluna in _COLUNAS_OBSERVACAO],
            payload_json_de_registro(registro),
        ]
        execute_sql(connection, _SQL_UPSERT, parametros)
        return "updated" if existente is not None else "inserted"

    def resolver_instrumento(
        self: FundamentalHistoryRepository, ticker: str
    ) -> int | None:
        """Resolve o instrumento existente pelo ticker, sem criar identidade."""
        with self._manager.connection() as conn:
            instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
        return instrumento_id

    def contar_observacoes(self: FundamentalHistoryRepository) -> int:
        """Retorna o total de observações arquivadas no banco."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT COUNT(*) FROM fundamento_observacao"
            ).fetchone()
        return int(linha[0]) if linha is not None else 0

    def listar_linhas(
        self: FundamentalHistoryRepository,
    ) -> list[LinhaFundamental]:
        """Lista todas as linhas persistidas para validação de equivalência."""
        colunas_sql = ", ".join(_COLUNAS_OBSERVACAO)
        with self._manager.connection() as conn:
            linhas = conn.execute(
                f"SELECT instrumento_id, data, {colunas_sql}, payload_json "
                "FROM fundamento_observacao ORDER BY instrumento_id, data"
            ).fetchall()
        return [
            LinhaFundamental(
                instrumento_id=int(linha[0]),
                data=str(linha[1]),
                colunas={
                    coluna: linha[2 + indice]
                    for indice, coluna in enumerate(_COLUNAS_OBSERVACAO)
                },
                payload_json=str(linha[-1]),
            )
            for linha in linhas
        ]

    def _observacoes_das_linhas(
        self: FundamentalHistoryRepository,
        ticker: str,
        linhas: list[tuple[object, ...]],
    ) -> list[ObservacaoFundamental]:
        """Decodifica linhas tolerando registros inválidos e versões antigas."""
        resultado: list[ObservacaoFundamental] = []
        normalizado = normalizar_ticker(ticker)
        for linha in linhas:
            momento = _data_de(linha[0])
            if momento is None:
                continue
            registro = self._decodificar(str(linha[1]), ticker, momento)
            if registro is None:
                continue
            resultado.append(
                ObservacaoFundamental(
                    ticker=normalizado,
                    data=momento,
                    analise=registro.analise,
                    schema_version=registro.schema_version,
                )
            )
        return resultado

    def _decodificar(
        self: FundamentalHistoryRepository,
        payload_json: str,
        ticker: str,
        data: date,
    ) -> RegistroFundamental | None:
        """Decodifica o payload, retornando ``None`` quando inválido."""
        try:
            return registro_de_payload(payload_json, ticker, data)
        except (
            PersistenceValidationError,
            PersistenceDecimalError,
            ValueError,
            TypeError,
            KeyError,
        ):
            return None

    def _imutavel(
        self: FundamentalHistoryRepository,
        linha: tuple[object, ...],
        ticker: str,
        data: date,
    ) -> bool:
        """Indica se a observação existente é completa e está na versão atual."""
        if linha[0] != self._schema_version or not bool(linha[1]):
            return False
        registro = self._decodificar(str(linha[3]), ticker, data)
        if registro is None:
            return False
        return versao_bdr_valida(registro, self._bdr_parser_version)

    def _limite(self: FundamentalHistoryRepository) -> date:
        """Retorna a data-limite da janela de leitura."""
        return self._now().date() - self._retention

    def _expirada(
        self: FundamentalHistoryRepository, data: date
    ) -> bool:
        """Indica se a data está fora da janela de leitura."""
        return data < self._limite()


def _data_de(valor: object) -> date | None:
    """Interpreta texto/data opcional em ``date``."""
    if isinstance(valor, date):
        return valor
    if valor is None:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


__all__ = ["FundamentalHistoryRepository", "LinhaFundamental"]
