"""Avaliação de elegibilidade e backfill do housekeeping."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import parse_dt
from flowscope.infrastructure.persistence.housekeeping_references import (
    referenciado_no_banco,
)
from flowscope.infrastructure.persistence.housekeeping_registry import (
    StoreRemovivel,
)
from flowscope.infrastructure.persistence.housekeeping_verification import (
    verificar_importacao,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.paths import DataPaths

logger = logging.getLogger("flowscope")



class AvaliadorElegibilidade:
    """Aplica as condições de elegibilidade e aciona backfill."""

    def __init__(
        self: AvaliadorElegibilidade,
        manager: DatabaseManager,
        paths: DataPaths,
        gateways: Mapping[str, object] | None = None,
    ) -> None:
        """Recebe gerenciador, caminhos e gateways de backfill."""
        self._manager = manager
        self._paths = paths
        self._gateways = dict(gateways or {})
        self._backfills: dict[str, bool] = {}
        self._backup_ok: dict[str, bool] = {}
        self._logger = logger

    def avaliar(
        self: AvaliadorElegibilidade,
        entrada: StoreRemovivel,
        path: Path,
        relativo: str,
        *,
        ttl_dias: int,
        agora: datetime,
        registrar_backfill: Callable[[str, str, datetime], None],
    ) -> tuple[bool, str, str | None]:
        """Retorna elegibilidade, motivo e hash do arquivo."""
        if not self._dentro_da_raiz(path):
            return False, "fora_da_raiz", None
        motivo = self._checar_dominio(entrada.dominio, agora, ttl_dias)
        if motivo is not None:
            return False, motivo, None
        if referenciado_no_banco(self._manager, relativo, self._logger):
            return False, "referenciado_no_banco", None
        estado, motivo_hash, hash_arquivo = verificar_importacao(
            self._manager, self._paths, entrada, path, relativo
        )
        if estado == "pendente":
            return self._com_backfill(
                entrada,
                path,
                relativo,
                agora,
                registrar_backfill,
                hash_arquivo,
            )
        if estado != "ok":
            return False, motivo_hash or "hash_divergente", hash_arquivo
        return True, "elegivel", hash_arquivo

    def _com_backfill(
        self: AvaliadorElegibilidade,
        entrada: StoreRemovivel,
        path: Path,
        relativo: str,
        agora: datetime,
        registrar_backfill: Callable[[str, str, datetime], None],
        hash_arquivo: str | None,
    ) -> tuple[bool, str, str | None]:
        """Executa backfill pendente e reavalia o hash."""
        if not self._executar_backfill(entrada.dominio, relativo, agora, registrar_backfill):
            return False, "backfill_falhou", hash_arquivo
        estado, motivo_hash, hash_arquivo = verificar_importacao(
            self._manager, self._paths, entrada, path, relativo
        )
        if estado == "pendente":
            return False, "backfill_incompleto", hash_arquivo
        if estado != "ok":
            return False, motivo_hash or "hash_divergente", hash_arquivo
        return True, "elegivel", hash_arquivo

    def _dentro_da_raiz(self: AvaliadorElegibilidade, path: Path) -> bool:
        """Verifica se o caminho resolvido permanece na raiz lógica."""
        try:
            path.resolve().relative_to(Path(self._paths.legacy_root).resolve())
        except (OSError, ValueError):
            return False
        return True

    def _checar_dominio(
        self: AvaliadorElegibilidade,
        dominio: str,
        agora: datetime,
        ttl_dias: int,
    ) -> str | None:
        """Valida cutover, equivalência, backup verificado e TTL."""
        row = self._estado_cutover(dominio)
        if row is None or str(row[0]) != "sqlite":
            return "dominio_em_legacy"
        if not bool(row[1]):
            return "equivalencia_nao_aprovada"
        backup_path = row[2]
        if not backup_path or not Path(str(backup_path)).exists():
            return "sem_backup_verificado"
        if not self._backup_ok_dominio(dominio, Path(str(backup_path))):
            return "backup_invalido"
        return self._checar_ttl(str(row[3]), Path(str(backup_path)), agora, ttl_dias)

    def _estado_cutover(
        self: AvaliadorElegibilidade, dominio: str
    ) -> tuple[object, ...] | None:
        """Lê o estado de cutover do domínio."""
        with self._manager.connection() as conn:
            row = conn.execute(
                "SELECT active_source, equivalence_validated, backup_path, "
                "updated_at FROM cutover_state WHERE domain = ?",
                (dominio,),
            ).fetchone()
        return tuple(row) if row is not None else None

    def _checar_ttl(
        self: AvaliadorElegibilidade,
        updated_at: str,
        backup_path: Path,
        agora: datetime,
        ttl_dias: int,
    ) -> str | None:
        """Avalia o TTL a partir do cutover/backup verificado."""
        ancora = parse_dt(updated_at)
        try:
            mtime = datetime.fromtimestamp(
                backup_path.stat().st_mtime, tz=UTC
            )
        except OSError:
            return "sem_referencia_temporal"
        candidatos = [inst for inst in (ancora, mtime) if inst is not None]
        if not candidatos:
            return "sem_referencia_temporal"
        if agora - min(candidatos) < timedelta(days=ttl_dias):
            return "dentro_do_ttl"
        return None

    def _backup_ok_dominio(
        self: AvaliadorElegibilidade, dominio: str, caminho: Path
    ) -> bool:
        """Verifica integridade do backup do domínio uma vez por execução."""
        if dominio in self._backup_ok:
            return self._backup_ok[dominio]
        try:
            ok = IntegrityChecker(self._manager).check_file(caminho).ok
        except Exception:
            ok = False
        self._backup_ok[dominio] = ok
        return ok

    def _executar_backfill(
        self: AvaliadorElegibilidade,
        dominio: str,
        relativo: str,
        agora: datetime,
        registrar: Callable[[str, str, datetime], None],
    ) -> bool:
        """Aciona o importador/validador do domínio uma vez por execução."""
        if dominio in self._backfills:
            return self._backfills[dominio]
        ok = self._rodar_backfill_gateway(dominio)
        self._backfills[dominio] = ok
        if ok:
            registrar(dominio, relativo, agora)
        return ok

    def _rodar_backfill_gateway(
        self: AvaliadorElegibilidade, dominio: str
    ) -> bool:
        """Executa importar + validar do gateway do domínio."""
        gateway = self._gateways.get(dominio)
        if gateway is None:
            return False
        try:
            gateway.importar_legado()  # type: ignore[attr-defined]
            validacao = gateway.validar_equivalencia()  # type: ignore[attr-defined]
            return bool(getattr(validacao, "passed", False))
        except Exception:
            self._logger.warning(
                "Housekeeping: backfill de %s falhou; remoção bloqueada",
                dominio,
                exc_info=True,
            )
            return False


__all__ = ["AvaliadorElegibilidade"]
