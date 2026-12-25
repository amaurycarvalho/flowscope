"""Verificação de hash atual versus ledger de importação no housekeeping."""

from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import sha256
from flowscope.infrastructure.persistence.housekeeping_registry import (
    StoreRemovivel,
)
from flowscope.infrastructure.persistence.paths import DataPaths

ResultadoVerificacao = tuple[str, str | None, str | None]


def verificar_importacao(
    manager: DatabaseManager,
    paths: DataPaths,
    entrada: StoreRemovivel,
    path: Path,
    relativo: str,
) -> ResultadoVerificacao:
    """Compara o hash atual do arquivo com o ledger de importação."""
    try:
        hash_arquivo = sha256(path)
    except OSError:
        return "invalido", "arquivo_ilegivel", None
    if entrada.csv_mercado:
        return _verificar_csv(manager, relativo, hash_arquivo)
    return _verificar_registros(
        manager, paths, entrada, path, hash_arquivo
    )


def _verificar_csv(
    manager: DatabaseManager, relativo: str, hash_arquivo: str
) -> ResultadoVerificacao:
    """Compara o hash do CSV com a proveniência persistida."""
    with manager.connection() as conn:
        linhas = conn.execute(
            "SELECT hash_sha256 FROM arquivo_mercado_b3 "
            "WHERE caminho_relativo = ?",
            (relativo,),
        ).fetchall()
    hashes = {str(linha[0]) for linha in linhas}
    if not hashes:
        return "pendente", "nao_importado", hash_arquivo
    if hash_arquivo not in hashes:
        return "divergente", "hash_divergente", hash_arquivo
    return "ok", None, hash_arquivo


def _verificar_registros(
    manager: DatabaseManager,
    paths: DataPaths,
    entrada: StoreRemovivel,
    path: Path,
    hash_arquivo: str,
) -> ResultadoVerificacao:
    """Compara os registros do arquivo com o ledger do domínio."""
    parser = entrada.parser
    if parser is None:
        return "fora_dominio", "fora_de_dominio_suportado", hash_arquivo
    try:
        records = list(parser(paths, path))
    except Exception:
        return "fora_dominio", "fora_de_dominio_suportado", hash_arquivo
    if not records:
        return "fora_dominio", "fora_de_dominio_suportado", hash_arquivo
    if any(not record.is_valid for record in records):
        return "invalido", "arquivo_invalido", hash_arquivo
    return _checar_ledger(manager, entrada, records, hash_arquivo)


def _checar_ledger(
    manager: DatabaseManager,
    entrada: StoreRemovivel,
    records: list,
    hash_arquivo: str,
) -> ResultadoVerificacao:
    """Compara cada registro com o hash registrado no ledger."""
    pendente = False
    with manager.connection() as conn:
        for record in records:
            linha = conn.execute(
                "SELECT content_hash FROM import_items "
                "WHERE domain = ? AND dataset = ? AND natural_key = ?",
                (entrada.dominio, entrada.dataset, record.natural_key),
            ).fetchone()
            if linha is None:
                pendente = True
                continue
            if str(linha[0]) != record.resolved_hash():
                return "divergente", "hash_divergente", hash_arquivo
    if pendente:
        return "pendente", "nao_importado", hash_arquivo
    return "ok", None, hash_arquivo


__all__ = ["verificar_importacao"]
