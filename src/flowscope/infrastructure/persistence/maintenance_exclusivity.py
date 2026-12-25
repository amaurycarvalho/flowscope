"""Exclusividade, métricas e utilidades do serviço de manutenção."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.action_lock import (
    ActionLock,
    OperacaoEmAndamento,
    caminho_lock_global,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.sql import execute as execute_sql

#: Margem mínima de espaço livre exigida antes do VACUUM.
MARGEM_VACUUM_MINIMA_BYTES = 1024 * 1024


@contextmanager
def exclusividade(
    manager: DatabaseManager,
    paths: DataPaths,
    espera: float,
) -> Iterator[None]:
    """Coordena locks de restauração/global e acesso exclusivo ao banco."""
    restore_lock = ActionLock(
        manager.db_path.with_name(f"{manager.db_path.name}.restore.lock")
    )
    global_lock = ActionLock(caminho=caminho_lock_global(paths.cache_dir))
    _adquirir(restore_lock, "restauração", espera)
    try:
        _adquirir(global_lock, "lock global", espera)
    except Exception:
        restore_lock.liberar()
        raise
    try:
        verificar_acesso_exclusivo(manager)
        yield
    finally:
        global_lock.liberar()
        restore_lock.liberar()


def _adquirir(lock: ActionLock, nome: str, espera: float) -> None:
    """Adquire um lock traduzindo contenção em erro de persistência."""
    try:
        lock.adquirir(esperar=espera)
    except OperacaoEmAndamento as exc:
        raise PersistenceError(
            f"Operação exclusiva bloqueada pelo {nome}"
        ) from exc


def verificar_acesso_exclusivo(manager: DatabaseManager) -> None:
    """Confirma que o banco aceita aquisição exclusiva agora."""
    try:
        with manager.connection() as conn:
            conn.execute("PRAGMA busy_timeout = 50")
            conn.execute("BEGIN EXCLUSIVE")
            conn.execute("ROLLBACK")
    except PersistenceError as exc:
        raise PersistenceError(
            "Escrita concorrente impede operação exclusiva"
        ) from exc


@contextmanager
def limite_attach_temporario(conn: sqlite3.Connection) -> Iterator[None]:
    """Permite o anexo interno transitório exigido pelo VACUUM."""
    codigo = getattr(sqlite3, "SQLITE_LIMIT_ATTACHED", None)
    if codigo is None:
        yield
        return
    anterior = int(conn.getlimit(codigo))
    conn.setlimit(codigo, max(anterior, 1))
    try:
        yield
    finally:
        conn.setlimit(codigo, anterior)


def checar_espaco_livre(
    manager: DatabaseManager, disk_usage: Callable[[Path], object]
) -> None:
    """Recusa VACUUM quando o espaço livre é insuficiente."""
    banco = manager.db_path
    tamanho = tamanho_arquivo(banco)
    necessario = tamanho + max(
        tamanho // 10, MARGEM_VACUUM_MINIMA_BYTES
    )
    livre = espaco_livre(disk_usage(banco.parent))
    if livre < necessario:
        raise PersistenceError(
            "Espaço livre insuficiente para VACUUM "
            f"(livre={livre}, necessário={necessario})"
        )


def metricas(manager: DatabaseManager) -> dict[str, int]:
    """Coleta tamanho do arquivo, páginas e freelist do banco."""
    with manager.connection() as conn:
        page_count = pragma_int(conn, "page_count")
        page_size = pragma_int(conn, "page_size")
        freelist = pragma_int(conn, "freelist_count")
    return {
        "tamanho_bytes": tamanho_arquivo(manager.db_path),
        "page_count": page_count,
        "page_size": page_size,
        "freelist_count": freelist,
    }


def detalhes_vacuum(
    backup_info: object,
    antes: dict[str, int],
    depois: dict[str, int],
) -> dict[str, object]:
    """Monta o relatório antes/depois do VACUUM."""
    backup_path = getattr(backup_info, "path", None)
    return {
        "backup_path": str(backup_path) if backup_path is not None else None,
        "tamanho_antes_bytes": antes["tamanho_bytes"],
        "tamanho_depois_bytes": depois["tamanho_bytes"],
        "espaco_recuperado_bytes": max(
            antes["tamanho_bytes"] - depois["tamanho_bytes"], 0
        ),
        "freelist_antes": antes["freelist_count"],
        "freelist_depois": depois["freelist_count"],
        "paginas_antes": antes["page_count"],
        "paginas_depois": depois["page_count"],
    }


_PRAGMAS_INT = {
    "page_count": "PRAGMA page_count",
    "page_size": "PRAGMA page_size",
    "freelist_count": "PRAGMA freelist_count",
}


def pragma_int(conn: sqlite3.Connection, pragma: str) -> int:
    """Lê um PRAGMA inteiro permitido da conexão."""
    sql = _PRAGMAS_INT.get(pragma)
    if sql is None:
        raise PersistenceValidationError(f"PRAGMA inválido: {pragma!r}")
    linha = execute_sql(conn, sql).fetchone()
    return int(linha[0]) if linha is not None else 0


def espaco_livre(uso: object) -> int:
    """Extrai o espaço livre de ``disk_usage`` (objeto ou tupla)."""
    livre = getattr(uso, "free", None)
    if livre is None and isinstance(uso, tuple) and len(uso) >= 3:
        livre = uso[2]
    return int(livre) if livre is not None else 0


def tamanho_arquivo(path: Path) -> int:
    """Retorna o tamanho em bytes ou zero."""
    try:
        return path.stat().st_size
    except OSError:
        return 0


def iso(valor: datetime) -> str:
    """Formata datetime em ISO-8601 UTC."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=UTC)
    return valor.astimezone(UTC).isoformat()


__all__ = [
    "MARGEM_VACUUM_MINIMA_BYTES",
    "checar_espaco_livre",
    "detalhes_vacuum",
    "espaco_livre",
    "exclusividade",
    "iso",
    "limite_attach_temporario",
    "metricas",
    "pragma_int",
    "tamanho_arquivo",
    "verificar_acesso_exclusivo",
]
