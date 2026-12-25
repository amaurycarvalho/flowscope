"""Consultas de metadados e datas válidas do histórico fundamentalista."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta

from flowscope.application.fundamental_cache_policy import hoje_local
from flowscope.application.fundamental_ports import (
    ObservacaoArmazenada,
    observacao_completa,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.fundamental_codecs import (
    RegistroFundamental,
    versao_bdr_valida,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_instrumento_existente,
)


def consultar_datas_validas(
    manager: DatabaseManager,
    tickers: Sequence[str],
    *,
    schema_version: int,
    retention: timedelta,
    now: Callable[[], datetime],
    bdr_parser_version: str | None,
    decodificar: Callable[[str, str, date], RegistroFundamental | None],
) -> list[date]:
    """Lista datas com cache válido para todos os tickers informados."""
    ids = _instrumentos_dos_tickers(manager, tickers)
    if ids is None:
        return []
    hoje = hoje_local(now())
    limite = hoje - retention
    candidatas = _datas_agregadas(
        manager, ids, limite, hoje, schema_version=schema_version
    )
    if not candidatas:
        return []
    return _filtrar_datas_integra(
        manager,
        ids,
        candidatas,
        schema_version=schema_version,
        bdr_parser_version=bdr_parser_version,
        decodificar=decodificar,
    )


def consultar_metadados(
    manager: DatabaseManager,
    ticker: str,
    data: date,
    *,
    schema_version: int,
    retention: timedelta,
    now: Callable[[], datetime],
    bdr_parser_version: str | None,
    decodificar: Callable[[str, str, date], RegistroFundamental | None],
) -> ObservacaoArmazenada | None:
    """Retorna observação com frescor, completude e versão do schema."""
    if data < now().date() - retention:
        return None
    linha = _linha_com_metadados(manager, ticker, data)
    if linha is None:
        return None
    versao, payload_json, completa, fetched_at = linha
    if versao != schema_version:
        return None
    registro = decodificar(payload_json, ticker, data)
    if registro is None:
        return None
    if registro.schema_version != schema_version:
        return None
    if not versao_bdr_valida(registro, bdr_parser_version):
        return None
    return ObservacaoArmazenada(
        analise=registro.analise,
        fetched_at=fetched_at,
        completa=bool(completa) and observacao_completa(registro.analise),
        schema_version=versao,
    )


def _instrumentos_dos_tickers(
    manager: DatabaseManager, tickers: Sequence[str]
) -> list[int] | None:
    """Resolve todos os tickers para IDs únicos, ou ``None`` se ausente."""
    normalizados = list(
        dict.fromkeys(
            ticker.strip().upper()
            for ticker in tickers
            if isinstance(ticker, str) and ticker.strip()
        )
    )
    if not normalizados:
        return None
    ids: list[int] = []
    with manager.connection() as conn:
        for ticker in normalizados:
            instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
            if instrumento_id is None:
                return None
            if instrumento_id not in ids:
                ids.append(instrumento_id)
    return ids


def _datas_agregadas(
    manager: DatabaseManager,
    ids: Sequence[int],
    limite: date,
    hoje: date,
    *,
    schema_version: int,
) -> list[date]:
    """Consulta as datas presentes para todos os IDs com filtros de cache."""
    marcadores = ", ".join("?" for _ in ids)
    sql = (
        "SELECT data FROM fundamento_observacao "
        "WHERE completa = 1 AND schema_version = ? "
        "AND data >= ? AND data <= ? "
        f"AND instrumento_id IN ({marcadores}) "
        "GROUP BY data HAVING COUNT(DISTINCT instrumento_id) = ? "
        "ORDER BY data"
    )
    parametros: list[object] = [
        schema_version,
        limite.isoformat(),
        hoje.isoformat(),
        *ids,
        len(ids),
    ]
    with manager.connection() as conn:
        linhas = conn.execute(sql, parametros).fetchall()
    return [
        momento
        for linha in linhas
        if (momento := _data_de(linha[0])) is not None
    ]


def _filtrar_datas_integra(
    manager: DatabaseManager,
    ids: Sequence[int],
    candidatas: Sequence[date],
    *,
    schema_version: int,
    bdr_parser_version: str | None,
    decodificar: Callable[[str, str, date], RegistroFundamental | None],
) -> list[date]:
    """Exclui datas com registro corrompido ou parser BDR inválido."""
    marcadores_ids = ", ".join("?" for _ in ids)
    marcadores_datas = ", ".join("?" for _ in candidatas)
    sql = (
        "SELECT instrumento_id, data, payload_json "
        "FROM fundamento_observacao "
        "WHERE completa = 1 AND schema_version = ? "
        f"AND instrumento_id IN ({marcadores_ids}) "
        f"AND data IN ({marcadores_datas})"
    )
    parametros: list[object] = [
        schema_version,
        *ids,
        *[data.isoformat() for data in candidatas],
    ]
    with manager.connection() as conn:
        linhas = conn.execute(sql, parametros).fetchall()
    validos_por_data = _validos_por_data(
        linhas,
        candidatas,
        bdr_parser_version=bdr_parser_version,
        decodificar=decodificar,
    )
    esperados = set(ids)
    return [
        data
        for data in candidatas
        if validos_por_data.get(data) == esperados
    ]


def _validos_por_data(
    linhas: Sequence[tuple[object, ...]],
    candidatas: Sequence[date],
    *,
    bdr_parser_version: str | None,
    decodificar: Callable[[str, str, date], RegistroFundamental | None],
) -> dict[date, set[int]]:
    """Mapeia cada data candidata aos instrumentos com registro íntegro."""
    validos: dict[date, set[int]] = {data: set() for data in candidatas}
    for linha in linhas:
        instrumento_id = int(linha[0])
        momento = _data_de(linha[1])
        if momento not in validos:
            continue
        if not _linha_integra(
            linha,
            momento,
            bdr_parser_version=bdr_parser_version,
            decodificar=decodificar,
        ):
            continue
        validos[momento].add(instrumento_id)
    return validos


def _linha_integra(
    linha: Sequence[object],
    momento: date,
    *,
    bdr_parser_version: str | None,
    decodificar: Callable[[str, str, date], RegistroFundamental | None],
) -> bool:
    """Indica se o payload da linha decodifica na versão de parser vigente."""
    registro = decodificar(str(linha[2]), str(linha[0]), momento)
    if registro is None:
        return False
    return versao_bdr_valida(registro, bdr_parser_version)


def _linha_com_metadados(
    manager: DatabaseManager, ticker: str, data: date
) -> tuple[int, str, bool, str | None] | None:
    """Obtém metadados persistidos da observação para a data pedida."""
    with manager.connection() as conn:
        instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
        if instrumento_id is None:
            return None
        linha = conn.execute(
            "SELECT schema_version, payload_json, completa, fetched_at "
            "FROM fundamento_observacao "
            "WHERE instrumento_id = ? AND data = ?",
            (instrumento_id, data.isoformat()),
        ).fetchone()
    if linha is None:
        return None
    return (
        int(linha[0]),
        str(linha[1]),
        bool(linha[2]),
        None if linha[3] is None else str(linha[3]),
    )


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


__all__ = ["consultar_datas_validas", "consultar_metadados"]
