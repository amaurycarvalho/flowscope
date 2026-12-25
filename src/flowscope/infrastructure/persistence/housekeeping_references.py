"""Checagem de referências a caminhos legados no banco SQLite."""

from __future__ import annotations

import logging

from flowscope.infrastructure.persistence.database import DatabaseManager

#: Tabelas/colunas que podem referenciar um caminho relativo do acervo.
REFERENCIAS: tuple[tuple[str, str], ...] = (
    ("arquivo_mercado_b3", "caminho_relativo"),
    ("documento", "chave_estavel"),
    ("documento_hash_registro", "caminho_relativo"),
    ("documento_url_registro", "caminho_relativo"),
    ("provento_evidencia", "documento_relativo"),
    ("guidance_avaliacao", "caminho_pdf"),
    ("mapa_mental_evidencia", "caminho_ou_url"),
    ("documento_busca", "caminho_estavel"),
)

_REFERENCIAS = REFERENCIAS


def referenciado_no_banco(
    manager: DatabaseManager,
    relativo: str,
    logger: logging.Logger | None = None,
) -> bool:
    """Indica se o caminho relativo está referenciado em alguma tabela."""
    log = logger or logging.getLogger("flowscope")
    with manager.connection() as conn:
        return any(
            _existe(conn, log, tabela, coluna, relativo)
            for tabela, coluna in _REFERENCIAS
        )


def _existe(
    conn: object,
    log: logging.Logger,
    tabela: str,
    coluna: str,
    relativo: str,
) -> bool:
    """Consulta uma tabela/coluna de referência, tolerando ausência."""
    try:
        row = conn.execute(  # type: ignore[attr-defined]
            f"SELECT 1 FROM {tabela} WHERE {coluna} = ? LIMIT 1",
            (relativo,),
        ).fetchone()
    except Exception:
        log.debug(
            "Housekeeping: tabela %s indisponível na checagem de referência",
            tabela,
        )
        return False
    return row is not None


__all__ = ["REFERENCIAS", "referenciado_no_banco"]
