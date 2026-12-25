"""Resolução de identidade por ticker na importação legada (I1)."""

from __future__ import annotations

from datetime import UTC, datetime

from flowscope.domain.market import TIPO_ALIAS_TICKER
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.market_repository_common import (
    _criar_instrumento,
    _instrumento_por_alias_ativo,
    _normalizar_alias,
    _salvar_alias,
)

#: Desfecho de resolução de identidade registrado no relatório.
IDENTIDADE_ATIVA = "alias_ativo"
IDENTIDADE_HISTORICA = "alias_historico"
IDENTIDADE_CRIADA = "instrumento_minimo_criado"
IDENTIDADE_AUSENTE = "ausente"


def normalizar_ticker(ticker: str) -> str:
    """Normaliza o ticker para busca e gravação de alias."""
    return _normalizar_alias(TIPO_ALIAS_TICKER, str(ticker or ""))


def resolver_instrumento_existente(
    connection: object, ticker: str
) -> tuple[int | None, str]:
    """Resolve por alias ativo e depois histórico, sem criar nem reativar."""
    normalizado = normalizar_ticker(ticker)
    if not normalizado:
        return None, IDENTIDADE_AUSENTE
    ativo = _instrumento_por_alias_ativo(
        connection, TIPO_ALIAS_TICKER, normalizado
    )
    if ativo is not None:
        return ativo, IDENTIDADE_ATIVA
    historico = _instrumento_por_alias_historico(connection, normalizado)
    if historico is not None:
        return historico, IDENTIDADE_HISTORICA
    return None, IDENTIDADE_AUSENTE


def resolver_ou_criar_instrumento(
    connection: object,
    ticker: str,
    *,
    fonte: str,
    observado_em: str | None = None,
) -> tuple[int, str]:
    """Resolve por alias ativo/histórico ou cria instrumento mínimo com alias."""
    normalizado = normalizar_ticker(ticker)
    if not normalizado:
        raise PersistenceValidationError(
            f"Ticker inválido para identidade: {ticker!r}"
        )
    existente = _instrumento_por_alias_ativo(
        connection, TIPO_ALIAS_TICKER, normalizado
    )
    if existente is not None:
        return existente, IDENTIDADE_ATIVA
    historico = _instrumento_por_alias_historico(connection, normalizado)
    if historico is not None:
        return historico, IDENTIDADE_HISTORICA
    agora = observado_em or datetime.now(UTC).isoformat()
    instrumento_id = _criar_instrumento(
        connection, categoria=None, mercado=None, agora=agora
    )
    _salvar_alias(
        connection,
        instrumento_id,
        tipo=TIPO_ALIAS_TICKER,
        valor=normalizado,
        fonte=fonte,
        observado_em=agora,
    )
    return instrumento_id, IDENTIDADE_CRIADA


def _instrumento_por_alias_historico(
    connection: object, normalizado: str
) -> int | None:
    """Retorna instrumento ligado a alias histórico do ticker, sem reativá-lo."""
    linha = connection.execute(  # type: ignore[attr-defined]
        "SELECT instrumento_id FROM instrumento_alias "
        "WHERE tipo = ? AND valor = ? AND vigente_ate IS NOT NULL "
        "ORDER BY id DESC LIMIT 1",
        (TIPO_ALIAS_TICKER, normalizado),
    ).fetchone()
    return int(linha[0]) if linha is not None else None


__all__ = [
    "IDENTIDADE_ATIVA",
    "IDENTIDADE_AUSENTE",
    "IDENTIDADE_CRIADA",
    "IDENTIDADE_HISTORICA",
    "normalizar_ticker",
    "resolver_instrumento_existente",
    "resolver_ou_criar_instrumento",
]
