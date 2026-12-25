"""Backup consistente, promoção atômica e retenção do banco SQLite local."""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flowscope.application.persistence_ports import BackupInfo
from flowscope.infrastructure.persistence import restore as restore_module
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceBackupError,
    PersistenceError,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.restore import ESPERA_RESTAURACAO_PADRAO
from flowscope.infrastructure.persistence.schema_meta import read_schema_version

_LOGGER = logging.getLogger("flowscope")

#: Quantidade padrão de backups retidos.
RETENCAO_QUANTIDADE_PADRAO = 10


class BackupService:
    """Gera backups consistentes, aplica retenção e restaura sob exclusividade."""

    def __init__(
        self: BackupService,
        manager: DatabaseManager,
        paths: DataPaths,
        *,
        retention_count: int | None = RETENCAO_QUANTIDADE_PADRAO,
        retention_days: int | None = None,
        expected_schema_version: int | None = None,
        restore_lock_timeout: float = ESPERA_RESTAURACAO_PADRAO,
        restore_wait_seconds: float = ESPERA_RESTAURACAO_PADRAO,
    ) -> None:
        """Configura o serviço com gerenciador central, caminhos e retenção."""
        self._manager = manager
        self._paths = paths
        self._retention_count = retention_count
        self._retention_days = retention_days
        self._expected_schema_version = expected_schema_version
        self._restore_lock_timeout = restore_lock_timeout
        self._restore_wait_seconds = restore_wait_seconds

    def create_backup(self: BackupService, *, label: str | None = None) -> BackupInfo:
        """Gera backup via API SQLite, valida e promove atomicamente."""
        self._paths.backups_dir.mkdir(parents=True, exist_ok=True)
        created_at = datetime.now(UTC)
        temporario = self._paths.backups_dir / f".tmp-{uuid.uuid4().hex}.db"
        try:
            schema_version = self._copy_database(temporario)
            self._verify_backup_file(temporario, schema_version)
            _remove_sidecars(temporario)
            destino = self._final_backup_path(created_at, label)
            info = self._promote_backup(temporario, destino, created_at, schema_version)
        except PersistenceBackupError as exc:
            _remove_temporary(temporario)
            _LOGGER.error("Backup rejeitado: %s", type(exc).__name__)
            raise
        except (OSError, PersistenceError) as exc:
            _remove_temporary(temporario)
            _LOGGER.error("Backup falhou: %s", type(exc).__name__)
            raise PersistenceBackupError(f"Falha ao gerar backup: {exc}") from exc
        self.prune_backups()
        return info

    def prune_backups(self: BackupService) -> int:
        """Remove backups excedentes por quantidade e/ou idade configuradas."""
        if not self._paths.backups_dir.exists():
            return 0
        arquivos = self._backup_files()
        removidos = 0
        if self._retention_days is not None:
            removidos += self._prune_by_age(arquivos)
            arquivos = self._backup_files()
        if self._retention_count is not None:
            excedente = len(arquivos) - max(int(self._retention_count), 0)
            for caminho in arquivos[: max(excedente, 0)]:
                caminho.unlink(missing_ok=True)
                removidos += 1
        return removidos

    def restore_backup(self: BackupService, backup_path: Path) -> None:
        """Restaura um backup validado sob exclusividade de escrita."""
        restore_module.restore_backup(
            self._manager,
            self._paths,
            backup_path,
            expected_schema_version=self._expected_schema_version,
            restore_lock_timeout=self._restore_lock_timeout,
            restore_wait_seconds=self._restore_wait_seconds,
        )

    def _copy_database(self: BackupService, temporario: Path) -> int:
        """Copia o banco em uso via ``Connection.backup()`` para arquivo temporário."""
        try:
            with self._manager.connection() as origem:
                versao = read_schema_version(origem)
                with self._manager.open_auxiliary(temporario) as destino:
                    origem.backup(destino)
            _remove_sidecars(temporario)
            return versao
        except Exception as exc:
            raise PersistenceBackupError(f"Backup SQLite falhou: {exc}") from exc

    def _verify_backup_file(self: BackupService, arquivo: Path, schema_version: int) -> None:
        """Verifica integridade e versão de schema do arquivo gerado."""
        report = IntegrityChecker(self._manager).check_file(arquivo)
        if not report.ok:
            raise PersistenceBackupError(
                "Backup gerado reprovado na integridade: "
                + "; ".join(report.messages)
            )
        try:
            with self._manager.open_isolated(arquivo) as connection:
                versao_arquivo = read_schema_version(connection)
        except PersistenceError as exc:
            raise PersistenceBackupError(
                f"Backup gerado ilegível na verificação de schema: {exc}"
            ) from exc
        if versao_arquivo != schema_version:
            raise PersistenceBackupError(
                f"Versão de schema divergente no backup: "
                f"{versao_arquivo} != {schema_version}"
            )

    def _promote_backup(
        self: BackupService,
        temporario: Path,
        destino: Path,
        created_at: datetime,
        schema_version: int,
    ) -> BackupInfo:
        """Calcula hash e promove o temporário ao nome final atomicamente."""
        digest = _sha256(temporario)
        tamanho = temporario.stat().st_size
        _fsync_file(temporario)
        os.replace(temporario, destino)
        _LOGGER.info("Backup promovido: %s", destino)
        return BackupInfo(
            path=destino,
            created_at=created_at,
            size_bytes=tamanho,
            schema_version=schema_version,
            sha256=digest,
        )

    def _final_backup_path(
        self: BackupService, created_at: datetime, label: str | None
    ) -> Path:
        """Compõe um nome de backup único com timestamp UTC e rótulo seguro."""
        timestamp = created_at.strftime("%Y%m%dT%H%M%S%fZ")
        sufixo = _sanitize_label(label)
        nome = (
            f"flowscope-{timestamp}-{sufixo}.db"
            if sufixo
            else f"flowscope-{timestamp}.db"
        )
        destino = self._paths.backups_dir / nome
        if destino.exists():
            destino = self._paths.backups_dir / (
                f"flowscope-{timestamp}-{uuid.uuid4().hex[:8]}.db"
            )
        return destino

    def _backup_files(self: BackupService) -> list[Path]:
        """Lista backups promovidos em ordem cronológica estável."""
        arquivos = [
            caminho
            for caminho in self._paths.backups_dir.glob("flowscope-*.db")
            if caminho.is_file()
        ]
        return sorted(arquivos, key=_backup_sort_key)

    def _prune_by_age(self: BackupService, arquivos: list[Path]) -> int:
        """Remove backups mais antigos que a retenção em dias."""
        if self._retention_days is None:
            return 0
        corte = datetime.now(UTC) - timedelta(
            days=max(int(self._retention_days), 0)
        )
        removidos = 0
        for caminho in arquivos:
            if _file_datetime(caminho) < corte:
                caminho.unlink(missing_ok=True)
                removidos += 1
        return removidos


def _remove_sidecars(path: Path) -> None:
    """Remove arquivos auxiliares ``-wal``/``-shm`` de um caminho SQLite."""
    for sufixo in ("-wal", "-shm"):
        Path(f"{path}{sufixo}").unlink(missing_ok=True)


def _remove_temporary(path: Path) -> None:
    """Remove um arquivo temporário de backup e seus sidecars."""
    path.unlink(missing_ok=True)
    _remove_sidecars(path)


def _sanitize_label(label: str | None) -> str:
    """Normaliza o rótulo do backup para uso seguro em nome de arquivo."""
    if not label:
        return ""
    permitidos = [
        caractere if caractere.isalnum() or caractere in "-_" else "-"
        for caractere in label.strip()
    ]
    return "".join(permitidos).strip("-")


def _sha256(path: Path) -> str:
    """Calcula o SHA-256 de um arquivo em blocos."""
    digest = hashlib.sha256()
    with path.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def _fsync_file(path: Path) -> None:
    """Força a persistência do arquivo em disco antes da promoção."""
    with path.open("rb") as arquivo:
        os.fsync(arquivo.fileno())


def _backup_sort_key(path: Path) -> tuple[float, str]:
    """Ordena backups por data de modificação e nome."""
    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = 0.0
    return (mtime, path.name)


def _file_datetime(path: Path) -> datetime:
    """Retorna a data de modificação do backup em UTC."""
    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)


__all__ = [
    "ESPERA_RESTAURACAO_PADRAO",
    "RETENCAO_QUANTIDADE_PADRAO",
    "BackupService",
]
