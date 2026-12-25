"""Verificação de integridade explícita e periódica em background."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flowscope.application.persistence_ports import IntegrityReport
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import (
    PersistenceConfig,
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.integrity import IntegrityChecker
from flowscope.infrastructure.persistence.maintenance_journal import (
    JournalManutencao,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_LOGGER = logging.getLogger("flowscope")


class IntegrityService:
    """Executa e registra verificações de integridade do banco."""

    def __init__(
        self: IntegrityService,
        manager: DatabaseManager,
        paths: DataPaths,
        *,
        checker: IntegrityChecker | None = None,
        journal: JournalManutencao | None = None,
        now: Callable[[], datetime] | None = None,
        logger_: logging.Logger | None = None,
        config_loader: Callable[[DataPaths], PersistenceConfig] | None = None,
    ) -> None:
        """Recebe gerenciador, caminhos e colaboradores injetáveis."""
        self._manager = manager
        self._paths = paths
        self._checker = checker or IntegrityChecker(manager)
        self._journal = journal or JournalManutencao(manager)
        self._now = now or (lambda: datetime.now(UTC))
        self._logger = logger_ or _LOGGER
        self._config_loader = config_loader or ler_configuracao_persistence

    def verificar(
        self: IntegrityService,
        arquivo: Path | str | None = None,
        *,
        periodico: bool = False,
    ) -> dict[str, object]:
        """Executa a verificação, registra o resultado e retorna o relatório."""
        if periodico and self._intervalo_vigente():
            self._logger.debug(
                "Verificação periódica de integridade pulada: intervalo vigente"
            )
            return {
                "sucesso": True,
                "executado": False,
                "motivo": "intervalo_vigente",
            }
        iniciado = self._now()
        run_id = self._journal.iniciar("integrity", iniciado)
        try:
            relatorio = self._executar(arquivo)
        except Exception as exc:
            self._logger.error(
                "Verificação de integridade falhou: %s", type(exc).__name__
            )
            self._journal.finalizar(
                run_id,
                status="failed",
                finished_at=self._now(),
                details={"erro": type(exc).__name__},
            )
            return {
                "sucesso": False,
                "executado": True,
                "ok": False,
                "messages": ["Falha ao verificar integridade"],
                "foreign_key_violations": [],
                "erro": str(exc),
            }
        return self._registrar_resultado(run_id, iniciado, relatorio, arquivo)

    def verificar_periodico(self: IntegrityService) -> dict[str, object]:
        """Executa verificação periódica respeitando o intervalo configurado."""
        return self.verificar(periodico=True)

    def verificar_em_background(
        self: IntegrityService, arquivo: Path | str | None = None
    ) -> threading.Thread:
        """Executa verificação explícita em thread de fundo."""
        return self._em_thread(
            lambda: self.verificar(arquivo), "flowscope-integridade"
        )

    def verificar_periodico_em_background(
        self: IntegrityService,
    ) -> threading.Thread:
        """Executa verificação periódica em thread de fundo."""
        return self._em_thread(
            self.verificar_periodico, "flowscope-integridade-periodica"
        )

    def _executar(
        self: IntegrityService, arquivo: Path | str | None
    ) -> IntegrityReport:
        """Seleciona banco principal ou arquivo candidato."""
        if arquivo is None:
            return self._checker.check()
        return self._checker.check_file(arquivo)

    def _intervalo_vigente(self: IntegrityService) -> bool:
        """Indica se há verificação registrada dentro do intervalo."""
        ultima = self._journal.ultima_execucao("integrity")
        if ultima is None:
            return False
        configuracao = self._config_loader(self._paths)
        return self._now() - ultima < timedelta(
            hours=configuracao.integrity_interval_hours
        )

    def _registrar_resultado(
        self: IntegrityService,
        run_id: int,
        iniciado: datetime,
        relatorio: IntegrityReport,
        arquivo: Path | str | None,
    ) -> dict[str, object]:
        """Grava o resultado no journal e loga sucesso ou falha."""
        finalizado = self._now()
        ok = relatorio.ok and not relatorio.foreign_key_violations
        detalhes: dict[str, object] = {
            "ok": ok,
            "messages": list(relatorio.messages),
            "foreign_key_violations": list(
                relatorio.foreign_key_violations
            ),
            "arquivo": str(arquivo) if arquivo is not None else None,
        }
        self._journal.finalizar(
            run_id,
            status="completed" if ok else "failed",
            finished_at=finalizado,
            details=detalhes,
        )
        if ok:
            self._logger.info("Verificação de integridade concluída: íntegro")
        else:
            self._logger.warning(
                "Verificação de integridade detectou problemas: "
                "mensagens=%d violacoes_fk=%d",
                len(relatorio.messages),
                len(relatorio.foreign_key_violations),
            )
        return {
            "sucesso": ok,
            "executado": True,
            "kind": "integrity",
            "run_id": run_id,
            "iniciado_em": _iso(iniciado),
            "finalizado_em": _iso(finalizado),
            "ok": ok,
            "messages": list(relatorio.messages),
            "foreign_key_violations": list(
                relatorio.foreign_key_violations
            ),
            "arquivo": str(arquivo) if arquivo is not None else None,
        }

    def _em_thread(
        self: IntegrityService,
        alvo: Callable[[], dict[str, object]],
        nome: str,
    ) -> threading.Thread:
        """Inicia thread daemon e retorna o objeto de thread."""

        def trabalhar() -> None:
            try:
                alvo()
            except Exception:
                self._logger.exception(
                    "Falha inesperada na verificação em background"
                )

        thread = threading.Thread(target=trabalhar, name=nome, daemon=True)
        thread.start()
        return thread


def _iso(valor: datetime) -> str:
    """Formata datetime em ISO-8601 UTC."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=UTC)
    return valor.astimezone(UTC).isoformat()


__all__ = ["IntegrityService"]
