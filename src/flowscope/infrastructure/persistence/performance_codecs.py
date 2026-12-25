"""Codec e validação numérica dos dados de Performance no SQLite.

Retornos, retorno do índice e excesso usam ``REAL`` justificado na matriz
decimal; observações e flags são inteiros. A decodificação rejeita texto
armazenado em coluna numérica, tratando o registro como inválido.
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.decimal_inventory import (
    DecimalCodec,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.performance_decimals import (
    TABLE_CACHE_TICKER,
    TABLE_SNAPSHOT_TICKER,
    performance_codec,
)

#: Campos REAL de cada tabela de tickers de Performance.
CAMPOS_REAIS: tuple[str, ...] = (
    "ticker_return",
    "index_return",
    "excess_pp",
)


class PerformanceCodec:
    """Codifica/decodifica valores numéricos de Performance pelo codec central."""

    def __init__(
        self: PerformanceCodec, decimal_codec: DecimalCodec | None = None
    ) -> None:
        """Associa o codec decimal central de Performance."""
        self._decimal = decimal_codec or performance_codec()

    @property
    def decimal_codec(self: PerformanceCodec) -> DecimalCodec:
        """Retorna o codec decimal central associado."""
        return self._decimal

    def encode_real(
        self: PerformanceCodec, table: str, field: str, value: object
    ) -> float:
        """Codifica um valor aproximado como REAL."""
        return float(self._decimal.encode(table, field, value))

    def decode_real(
        self: PerformanceCodec, table: str, field: str, stored: object
    ) -> float:
        """Decodifica um REAL rejeitando texto ou tipo inválido."""
        return float(self._decimal.decode(table, field, stored))

    def encode_ticker(
        self: PerformanceCodec, table: str, item: dict[str, object]
    ) -> dict[str, object]:
        """Valida e converte os campos numéricos de um ticker."""
        if not isinstance(item, dict):
            raise PersistenceValidationError(
                "Ticker de performance deve ser um objeto"
            )
        ticker = item.get("ticker")
        if not isinstance(ticker, str) or not ticker.strip():
            raise PersistenceValidationError(
                "Ticker de performance sem identificador"
            )
        try:
            observacoes = item["observations"]
            if isinstance(observacoes, bool) or not isinstance(
                observacoes, int
            ):
                raise PersistenceValidationError(
                    "Observações de performance devem ser inteiras"
                )
            return {
                "ticker": ticker,
                **{
                    campo: self.encode_real(table, campo, item[campo])
                    for campo in CAMPOS_REAIS
                },
                "observations": int(observacoes),
                "suspicious_event": 1
                if bool(item.get("suspicious_event", False))
                else 0,
            }
        except KeyError as exc:
            raise PersistenceValidationError(
                f"Ticker de performance sem campo obrigatório: {exc}"
            ) from exc

    def decode_ticker(
        self: PerformanceCodec,
        table: str,
        ticker: str,
        ticker_return: object,
        index_return: object,
        excess_pp: object,
        observations: object,
        suspicious_event: object,
    ) -> dict[str, object]:
        """Reconstrói um ticker a partir de colunas numéricas do banco."""
        if not isinstance(observations, int) or isinstance(observations, bool):
            raise PersistenceDecimalError(
                f"Observações inválidas: {observations!r}"
            )
        if isinstance(suspicious_event, bool):
            flag = suspicious_event
        elif isinstance(suspicious_event, int):
            flag = bool(suspicious_event)
        else:
            raise PersistenceDecimalError(
                f"Flag inválida: {suspicious_event!r}"
            )
        return {
            "ticker": ticker,
            "ticker_return": self.decode_real(
                table, "ticker_return", ticker_return
            ),
            "index_return": self.decode_real(
                table, "index_return", index_return
            ),
            "excess_pp": self.decode_real(table, "excess_pp", excess_pp),
            "observations": observations,
            "suspicious_event": flag,
        }


__all__ = [
    "CAMPOS_REAIS",
    "TABLE_CACHE_TICKER",
    "TABLE_SNAPSHOT_TICKER",
    "PerformanceCodec",
]
