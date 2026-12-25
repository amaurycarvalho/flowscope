"""Análise guiada de restauração de backup com bloqueio de legado removido."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError
from flowscope.infrastructure.persistence.housekeeping_config import parse_dt
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.schema_meta import read_schema_version

_MOTIVO_BLOQUEIO = "backup_anterior_importacao_legado_removido"


class RestoreAdvisor:
    """Compara candidato e banco atual e verifica bloqueio de restauração."""

    def __init__(
        self: RestoreAdvisor,
        manager: DatabaseManager,
        *,
        integrity: IntegrityChecker | None = None,
    ) -> None:
        """Recebe gerenciador e verificador de integridade."""
        self._manager = manager
        self._integrity = integrity or IntegrityChecker(manager)

    def avaliar(self: RestoreAdvisor, caminho: Path | str) -> dict[str, object]:
        """Retorna comparação candidato × atual e eventual bloqueio."""
        candidato = Path(caminho)
        info_candidato = self._info_candidato(candidato)
        info_atual = self._info_atual()
        bloqueio = self._avaliar_bloqueio(candidato, info_candidato)
        return {
            "candidato": info_candidato,
            "atual": info_atual,
            "bloqueio": bloqueio,
        }

    def _info_candidato(
        self: RestoreAdvisor, candidato: Path
    ) -> dict[str, object]:
        """Coleta tamanho, data, integridade e schema do candidato."""
        info: dict[str, object] = {
            "path": str(candidato),
            "existe": candidato.is_file(),
            "size_bytes": _tamanho(candidato),
            "modificado_em": _modificado_em(candidato),
            "integridade_ok": False,
            "schema_version": None,
        }
        if not candidato.is_file():
            return info
        relatorio = self._integrity.check_file(candidato)
        info["integridade_ok"] = relatorio.ok
        info["mensagens"] = list(relatorio.messages)
        try:
            with self._manager.open_isolated(candidato) as conn:
                info["schema_version"] = read_schema_version(conn)
        except PersistenceError:
            info["schema_version"] = None
        return info

    def _info_atual(self: RestoreAdvisor) -> dict[str, object]:
        """Coleta tamanho, data e schema do banco atual."""
        db_path = self._manager.db_path
        info: dict[str, object] = {
            "path": str(db_path),
            "existe": db_path.is_file(),
            "size_bytes": _tamanho(db_path),
            "modificado_em": _modificado_em(db_path),
            "schema_version": None,
        }
        if not db_path.is_file():
            return info
        try:
            with self._manager.connection() as conn:
                info["schema_version"] = read_schema_version(conn)
        except PersistenceError:
            info["schema_version"] = None
        return info

    def _avaliar_bloqueio(
        self: RestoreAdvisor,
        candidato: Path,
        info_candidato: dict[str, object],
    ) -> dict[str, object] | None:
        """Bloqueia restauração anterior à importação após remoção legada."""
        if not candidato.is_file():
            return None
        if info_candidato.get("integridade_ok") is False:
            return None
        instante_backup = _instante_backup(candidato)
        ultima_importacao = _ultima_importacao(self._manager)
        if instante_backup is None or ultima_importacao is None:
            return None
        if instante_backup >= ultima_importacao:
            return None
        if not _legado_removido(self._manager):
            return None
        return {
            "motivo": _MOTIVO_BLOQUEIO,
            "mensagem": (
                "Backup anterior à importação e arquivos legados já removidos "
                "pelo housekeeping; restauração bloqueada."
            ),
            "backup_em": instante_backup.isoformat(),
            "ultima_importacao_em": ultima_importacao.isoformat(),
        }


def _instante_backup(candidato: Path) -> datetime | None:
    """Retorna o instante de modificação do backup em UTC."""
    try:
        return datetime.fromtimestamp(candidato.stat().st_mtime, tz=UTC)
    except OSError:
        return None


def _ultima_importacao(manager: DatabaseManager) -> datetime | None:
    """Retorna o instante da última importação registrada."""
    try:
        with manager.connection() as conn:
            linha = conn.execute(
                "SELECT MAX(COALESCE(finished_at, started_at)) FROM import_runs"
            ).fetchone()
    except PersistenceError:
        return None
    if linha is None or linha[0] is None:
        return None
    return parse_dt(linha[0])


def _legado_removido(manager: DatabaseManager) -> bool:
    """Indica se o housekeeping já removeu algum arquivo legado."""
    try:
        with manager.connection() as conn:
            linha = conn.execute(
                "SELECT 1 FROM housekeeping_items "
                "WHERE acao = 'removido' LIMIT 1"
            ).fetchone()
    except PersistenceError:
        return False
    return linha is not None


def _tamanho(path: Path) -> int:
    """Retorna o tamanho em bytes ou zero."""
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _modificado_em(path: Path) -> str | None:
    """Retorna o instante de modificação ISO em UTC, ou ``None``."""
    try:
        return datetime.fromtimestamp(
            path.stat().st_mtime, tz=UTC
        ).isoformat()
    except OSError:
        return None


__all__ = ["RestoreAdvisor"]
