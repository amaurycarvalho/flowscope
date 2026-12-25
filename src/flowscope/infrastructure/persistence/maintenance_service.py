"""Serviço de manutenção controlada da persistência SQLite."""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flowscope.infrastructure.persistence import (
    maintenance_exclusivity as mx,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.housekeeping_config import (
    PersistenceConfig,
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.maintenance_journal import (
    JournalManutencao,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.sql import execute as execute_sql

_LOGGER = logging.getLogger("flowscope")

_PRAGMAS_CHECKPOINT = {
    "PASSIVE": "PRAGMA wal_checkpoint(PASSIVE)",
    "FULL": "PRAGMA wal_checkpoint(FULL)",
    "RESTART": "PRAGMA wal_checkpoint(RESTART)",
    "TRUNCATE": "PRAGMA wal_checkpoint(TRUNCATE)",
}


class MaintenanceService:
    """Executa optimize, checkpoint, integridade e VACUUM com journal."""

    def __init__(
        self: MaintenanceService,
        manager: DatabaseManager,
        paths: DataPaths,
        backup: object,
        *,
        journal: JournalManutencao | None = None,
        now: Callable[[], datetime] | None = None,
        logger_: logging.Logger | None = None,
        config_loader: Callable[[DataPaths], PersistenceConfig] | None = None,
        disk_usage: Callable[[Path], object] = shutil.disk_usage,
        espera_lock: float = 1.0,
    ) -> None:
        """Recebe gerenciador, caminhos, backup e dependências injetáveis."""
        self._manager = manager
        self._paths = paths
        self._backup = backup
        self._journal = journal or JournalManutencao(manager)
        self._now = now or (lambda: datetime.now(UTC))
        self._logger = logger_ or _LOGGER
        self._config_loader = config_loader or ler_configuracao_persistence
        self._disk_usage = disk_usage
        self._espera_lock = espera_lock

    @property
    def journal(self: MaintenanceService) -> JournalManutencao:
        """Expõe o journal de manutenção compartilhado."""
        return self._journal

    def manutencao_automatica(
        self: MaintenanceService, *, escreveu: bool = True
    ) -> dict[str, object]:
        """Executa optimize e checkpoint após escrita, respeitando intervalo."""
        if not escreveu:
            self._logger.debug(
                "Manutenção automática: leitura pura; nada a fazer"
            )
            return {
                "sucesso": True,
                "executado": False,
                "motivo": "leitura_pura",
            }
        configuracao = self._config_loader(self._paths)
        instante = self._now()
        ultima = self._journal.ultima_execucao(
            "optimize", status="completed"
        )
        if ultima is not None and (
            instante - ultima
            < timedelta(hours=configuracao.optimize_interval_hours)
        ):
            self._logger.debug(
                "Manutenção automática pulada: intervalo vigente"
            )
            return {
                "sucesso": True,
                "executado": False,
                "motivo": "intervalo_vigente",
            }
        try:
            optimize = self._executar_optimize()
            checkpoint = self._executar_checkpoint(
                modo="PASSIVE", exclusivo=False
            )
        except Exception as exc:
            self._logger.error(
                "Falha na manutenção automática: %s", type(exc).__name__
            )
            return {
                "sucesso": False,
                "executado": False,
                "motivo": "falha",
                "erro": str(exc),
            }
        self._logger.info(
            "Manutenção automática executada: optimize e checkpoint WAL"
        )
        return {
            "sucesso": True,
            "executado": True,
            "motivo": None,
            "optimize": optimize,
            "checkpoint": checkpoint,
        }

    def otimizar(self: MaintenanceService) -> dict[str, object]:
        """Executa ``PRAGMA optimize`` explicitamente e registra o journal."""
        return self._executar_optimize()

    def checkpoint(
        self: MaintenanceService, *, modo: str = "TRUNCATE"
    ) -> dict[str, object]:
        """Executa checkpoint do WAL sob exclusividade e registra o journal."""
        return self._executar_checkpoint(
            modo=modo, exclusivo=(modo.upper() == "TRUNCATE")
        )

    def vacuum(
        self: MaintenanceService, *, confirmado: bool = False
    ) -> dict[str, object]:
        """Executa VACUUM explícito após backup, espaço e exclusividade."""
        if not confirmado:
            raise PersistenceValidationError(
                "VACUUM exige confirmação explícita"
            )
        iniciado = self._now()
        run_id = self._journal.iniciar("vacuum", iniciado)
        try:
            detalhes = self._executar_vacuum()
            finalizado = self._now()
            self._journal.finalizar(
                run_id,
                status="completed",
                finished_at=finalizado,
                details=detalhes,
            )
            self._logger.info(
                "Manutenção: VACUUM concluído; recuperado=%s bytes",
                detalhes["espaco_recuperado_bytes"],
            )
            return {
                "sucesso": True,
                "kind": "vacuum",
                "run_id": run_id,
                "iniciado_em": mx.iso(iniciado),
                "finalizado_em": mx.iso(finalizado),
                **detalhes,
            }
        except Exception as exc:
            self._registrar_falha(run_id, "vacuum", exc)
            if isinstance(exc, PersistenceError):
                raise
            raise PersistenceError(f"Falha no VACUUM: {exc}") from exc

    def _executar_vacuum(self: MaintenanceService) -> dict[str, object]:
        """Executa o VACUUM e devolve os detalhes antes/depois."""
        with mx.exclusividade(
            self._manager, self._paths, self._espera_lock
        ):
            mx.checar_espaco_livre(self._manager, self._disk_usage)
            backup_info = self._backup.create_backup(label="pre-vacuum")
            antes = mx.metricas(self._manager)
            with self._manager.connection() as conn:
                with mx.limite_attach_temporario(conn):
                    conn.execute("VACUUM")
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            depois = mx.metricas(self._manager)
        return mx.detalhes_vacuum(backup_info, antes, depois)

    def _executar_optimize(self: MaintenanceService) -> dict[str, object]:
        """Executa e registra ``PRAGMA optimize``."""
        iniciado = self._now()
        run_id = self._journal.iniciar("optimize", iniciado)
        try:
            with self._manager.connection() as conn:
                linhas = conn.execute("PRAGMA optimize").fetchall()
            detalhes = {
                "resultado": [str(linha[0]) for linha in linhas]
            }
            finalizado = self._now()
            self._journal.finalizar(
                run_id,
                status="completed",
                finished_at=finalizado,
                details=detalhes,
            )
            self._logger.info("Manutenção: PRAGMA optimize concluído")
            return {
                "sucesso": True,
                "kind": "optimize",
                "run_id": run_id,
                "iniciado_em": mx.iso(iniciado),
                "finalizado_em": mx.iso(finalizado),
                "detalhes": detalhes,
            }
        except Exception as exc:
            self._registrar_falha(run_id, "optimize", exc)
            raise PersistenceError(
                f"Falha ao executar PRAGMA optimize: {exc}"
            ) from exc

    def _executar_checkpoint(
        self: MaintenanceService,
        *,
        modo: str,
        exclusivo: bool,
    ) -> dict[str, object]:
        """Executa e registra checkpoint do WAL."""
        modo_seguro = modo.upper()
        iniciado = self._now()
        run_id = self._journal.iniciar("checkpoint", iniciado)
        try:
            if exclusivo:
                with mx.exclusividade(
                    self._manager, self._paths, self._espera_lock
                ):
                    detalhes = self._checkpoint(modo_seguro)
            else:
                detalhes = self._checkpoint(modo_seguro)
            finalizado = self._now()
            self._journal.finalizar(
                run_id,
                status="completed",
                finished_at=finalizado,
                details=detalhes,
            )
            self._logger.info(
                "Manutenção: checkpoint WAL (%s) concluído", modo_seguro
            )
            return {
                "sucesso": True,
                "kind": "checkpoint",
                "run_id": run_id,
                "modo": modo_seguro,
                "iniciado_em": mx.iso(iniciado),
                "finalizado_em": mx.iso(finalizado),
                "detalhes": detalhes,
            }
        except Exception as exc:
            self._registrar_falha(run_id, "checkpoint", exc)
            if isinstance(exc, PersistenceError):
                raise
            raise PersistenceError(
                f"Falha no checkpoint WAL: {exc}"
            ) from exc

    def _checkpoint(self: MaintenanceService, modo: str) -> dict[str, object]:
        """Executa o PRAGMA de checkpoint e devolve contadores."""
        sql = _PRAGMAS_CHECKPOINT.get(modo)
        if sql is None:
            raise PersistenceValidationError(
                f"Modo de checkpoint inválido: {modo}"
            )
        with self._manager.connection() as conn:
            linha = execute_sql(conn, sql).fetchone()
        return {
            "modo": modo,
            "busy": int(linha[0]) if linha else 0,
            "log": int(linha[1]) if linha else 0,
            "checkpointed": int(linha[2]) if linha else 0,
        }

    def _registrar_falha(
        self: MaintenanceService,
        run_id: int,
        kind: str,
        exc: BaseException,
    ) -> None:
        """Registra a falha no journal e no log sem dados sensíveis."""
        try:
            self._journal.finalizar(
                run_id,
                status="failed",
                finished_at=self._now(),
                details={"erro": type(exc).__name__},
            )
        except Exception:
            self._logger.warning(
                "Falha ao registrar manutenção %s no journal", kind
            )
        self._logger.error(
            "Manutenção %s falhou: %s", kind, type(exc).__name__
        )


__all__ = ["MaintenanceService"]
