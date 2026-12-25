"""Housekeeping automático dos stores legados migrados, com TTL e journal."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from pathlib import Path

from flowscope.infrastructure.action_lock import (
    ActionLock,
    OperacaoEmAndamento,
    caminho_lock_global,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import (
    JANELA_MINIMA_HORAS,
    JANELA_PADRAO_HORAS,
    TTL_MINIMO_DIAS,
    TTL_PADRAO_DIAS,
    ler_config_persistence,
)
from flowscope.infrastructure.persistence.housekeeping_config import (
    agora as _agora,
)
from flowscope.infrastructure.persistence.housekeeping_eligibility import (
    AvaliadorElegibilidade,
)
from flowscope.infrastructure.persistence.housekeeping_journal import (
    JournalHousekeeping,
)
from flowscope.infrastructure.persistence.housekeeping_registry import (
    STORES_REMOVEIS,
    StoreRemovivel,
    classificar_protegido,
    corresponde_allowlist,
)
from flowscope.infrastructure.persistence.paths import DataPaths

logger = logging.getLogger("flowscope")


class HousekeepingService:
    """Executa o housekeeping seguro, idempotente e auditável."""

    def __init__(
        self: HousekeepingService,
        manager: DatabaseManager,
        paths: DataPaths,
        gateways: Mapping[str, object] | None = None,
        *,
        registry: tuple[StoreRemovivel, ...] = STORES_REMOVEIS,
        now: Callable[[], datetime] | None = None,
        logger_: logging.Logger | None = None,
    ) -> None:
        """Recebe gerenciador, caminhos, gateways de backfill e relógio."""
        self._manager = manager
        self._paths = paths
        self._registry = tuple(registry)
        self._now = now or _agora
        self._logger = logger_ or logger
        self._elegibilidade = AvaliadorElegibilidade(
            manager, paths, gateways
        )
        self._journal = JournalHousekeeping(manager)

    def executar(
        self: HousekeepingService,
        *,
        dry_run: bool = False,
        espera_lock: float = 5.0,
        automatico: bool = False,
    ) -> dict[str, object]:
        """Executa o housekeeping e devolve o relatório estruturado."""
        instante = self._now()
        ttl_dias, janela_horas = ler_config_persistence(self._paths)
        lock = ActionLock(caminho=caminho_lock_global(self._paths.cache_dir))
        try:
            lock.adquirir(esperar=espera_lock)
        except OperacaoEmAndamento:
            return self._relatorio_ignorado(
                dry_run=dry_run,
                automatico=automatico,
                ttl_dias=ttl_dias,
                instante=instante,
                motivo="operacao_em_andamento",
                bloqueado=True,
            )
        try:
            motivo = (
                self._verificar_automatico(instante, janela_horas)
                if automatico
                else None
            )
            if motivo is not None:
                return self._relatorio_ignorado(
                    dry_run=dry_run,
                    automatico=automatico,
                    ttl_dias=ttl_dias,
                    instante=instante,
                    motivo=motivo,
                )
            return self._executar_bloqueado(
                dry_run=dry_run,
                automatico=automatico,
                ttl_dias=ttl_dias,
                instante=instante,
            )
        finally:
            lock.liberar()

    def _verificar_automatico(
        self: HousekeepingService, instante: datetime, janela_horas: int
    ) -> str | None:
        """Indica por que a execução automática deve ser pulada, se preciso."""
        if not self._journal.existe_dominio_sqlite():
            return "sem_dominio_sqlite"
        ultima = self._journal.ultima_execucao()
        if ultima is not None and (
            instante - ultima < timedelta(hours=janela_horas)
        ):
            return "janela_vigente"
        return None

    def _relatorio_ignorado(
        self: HousekeepingService,
        *,
        dry_run: bool,
        automatico: bool,
        ttl_dias: int,
        instante: datetime,
        motivo: str,
        bloqueado: bool = False,
    ) -> dict[str, object]:
        """Monta relatório de execução não realizada."""
        return {
            "sucesso": not bloqueado,
            "bloqueado": bloqueado,
            "dry_run": dry_run,
            "automatico": automatico,
            "run_id": None,
            "ttl_days": ttl_dias,
            "iniciado_em": instante.isoformat(),
            "finalizado_em": instante.isoformat(),
            "total_candidatos": 0,
            "removidos": 0,
            "preservados": 0,
            "falhas": 0,
            "elegiveis": [],
            "itens": [],
            "motivo": motivo,
        }

    def _executar_bloqueado(
        self: HousekeepingService,
        *,
        dry_run: bool,
        automatico: bool,
        ttl_dias: int,
        instante: datetime,
    ) -> dict[str, object]:
        """Executa a varredura já sob o lock global."""
        run_id = self._journal.iniciar_run(instante, dry_run, ttl_dias)
        estado = self._novo_estado(run_id, dry_run, automatico, ttl_dias, instante)
        try:
            self._varrer_raiz(
                estado, ttl_dias=ttl_dias, instante=instante, dry_run=dry_run
            )
            if not dry_run and int(estado["removidos"]) > 0:
                self._limpar_diretorios_vazios()
        except Exception:
            self._flush_pendentes(estado, self._now())
            self._journal.finalizar_run(
                run_id,
                status="failed",
                finalizado=self._now(),
                total_candidatos=int(estado["total_candidatos"]),
                removidos=int(estado["removidos"]),
                preservados=int(estado["preservados"]),
                falhas=int(estado["falhas"]),
                itens=estado["itens"],  # type: ignore[arg-type]
            )
            raise
        finalizado = self._now()
        self._flush_pendentes(estado, finalizado)
        self._journal.finalizar_run(
            run_id,
            status="completed",
            finalizado=finalizado,
            total_candidatos=int(estado["total_candidatos"]),
            removidos=int(estado["removidos"]),
            preservados=int(estado["preservados"]),
            falhas=int(estado["falhas"]),
            itens=estado["itens"],  # type: ignore[arg-type]
        )
        return self._montar_relatorio(estado, finalizado)

    def _limpar_diretorios_vazios(self: HousekeepingService) -> None:
        """Remove diretórios legados vazios após as remoções."""
        root = Path(self._paths.legacy_root)
        if not root.is_dir():
            return
        diretorios = sorted(
            (p for p in root.rglob("*") if p.is_dir()),
            key=lambda p: len(p.parts),
            reverse=True,
        )
        for diretorio in diretorios:
            try:
                if not any(diretorio.iterdir()):
                    diretorio.rmdir()
            except OSError:
                continue

    def _novo_estado(
        self: HousekeepingService,
        run_id: int,
        dry_run: bool,
        automatico: bool,
        ttl_dias: int,
        instante: datetime,
    ) -> dict[str, object]:
        """Inicializa o estado acumulado do relatório."""
        return {
            "run_id": run_id,
            "dry_run": dry_run,
            "automatico": automatico,
            "ttl_dias": ttl_dias,
            "iniciado_em": instante.isoformat(),
            "total_candidatos": 0,
            "removidos": 0,
            "preservados": 0,
            "falhas": 0,
            "elegiveis": [],
            "itens": [],
            "_pendentes": [],
        }

    def _varrer_raiz(
        self: HousekeepingService,
        estado: dict[str, object],
        *,
        ttl_dias: int,
        instante: datetime,
        dry_run: bool,
    ) -> None:
        """Percorre a raiz lógica classificando candidatos e protegidos."""
        root = Path(self._paths.legacy_root)
        if not root.is_dir():
            return
        for path in sorted(root.rglob("*")):
            if path.is_file():
                self._processar_arquivo(
                    estado, root, path, ttl_dias=ttl_dias, instante=instante, dry_run=dry_run
                )

    def _processar_arquivo(
        self: HousekeepingService,
        estado: dict[str, object],
        root: Path,
        path: Path,
        *,
        ttl_dias: int,
        instante: datetime,
        dry_run: bool,
    ) -> None:
        """Classifica e processa um arquivo encontrado na raiz."""
        try:
            relativo = path.relative_to(root).as_posix()
        except ValueError:
            return
        grupo = classificar_protegido(relativo, fallback=False)
        entrada = (
            None
            if grupo is not None
            else corresponde_allowlist(relativo, self._registry)
        )
        if entrada is None:
            grupo = grupo or classificar_protegido(relativo)
            if grupo is not None:
                self._registrar_preservado(
                    estado, relativo, f"protegido:{grupo}", instante
                )
            return
        self._processar_candidato(
            estado,
            entrada,
            path,
            relativo,
            ttl_dias=ttl_dias,
            instante=instante,
            dry_run=dry_run,
        )

    def _processar_candidato(
        self: HousekeepingService,
        estado: dict[str, object],
        entrada: StoreRemovivel,
        path: Path,
        relativo: str,
        *,
        ttl_dias: int,
        instante: datetime,
        dry_run: bool,
    ) -> None:
        """Avalia e (quando elegível) remove um candidato."""
        estado["total_candidatos"] = int(estado["total_candidatos"]) + 1
        run_id = int(estado["run_id"])
        elegivel, motivo, hash_arquivo = self._elegibilidade.avaliar(
            entrada,
            path,
            relativo,
            ttl_dias=ttl_dias,
            agora=instante,
            registrar_backfill=lambda dominio, rel, quando: (
                self._journal.registrar_backfill(
                    run_id, dominio, rel, quando
                )
            ),
        )
        if not elegivel:
            self._registrar_preservado(
                estado, relativo, motivo, instante, entrada=entrada,
                hash_arquivo=hash_arquivo,
            )
            return
        if dry_run:
            self._registrar_preservado(
                estado, relativo, "elegivel_dry_run", instante,
                entrada=entrada, hash_arquivo=hash_arquivo, elegivel=True,
            )
            return
        self._remover_item(
            estado, entrada, path, relativo, instante, hash_arquivo
        )

    def _remover_item(
        self: HousekeepingService,
        estado: dict[str, object],
        entrada: StoreRemovivel,
        path: Path,
        relativo: str,
        instante: datetime,
        hash_arquivo: str | None,
    ) -> None:
        """Tenta remover um item elegível, registrando falha parcial."""
        try:
            path.unlink()
        except OSError as exc:
            self._logger.warning(
                "Housekeeping: falha ao remover %s: %s", relativo, exc
            )
            item = self._item(
                entrada, relativo, "falha", f"falha_remocao: {exc}",
                True, hash_arquivo,
            )
            self._registrar_estado(estado, item, instante)
            estado["falhas"] = int(estado["falhas"]) + 1
            return
        item = self._item(
            entrada, relativo, "removido", "ttl_vencido", True, hash_arquivo
        )
        self._registrar_estado(estado, item, instante)
        estado["removidos"] = int(estado["removidos"]) + 1
        estado["elegiveis"].append(relativo)  # type: ignore[union-attr]

    def _registrar_preservado(
        self: HousekeepingService,
        estado: dict[str, object],
        relativo: str,
        motivo: str,
        instante: datetime,
        *,
        entrada: StoreRemovivel | None = None,
        hash_arquivo: str | None = None,
        elegivel: bool = False,
    ) -> None:
        """Registra um item preservado no relatório e no journal."""
        item = self._item(
            entrada, relativo, "preservado", motivo, elegivel, hash_arquivo
        )
        self._registrar_estado(estado, item, instante)
        estado["preservados"] = int(estado["preservados"]) + 1
        if elegivel:
            estado["elegiveis"].append(relativo)  # type: ignore[union-attr]

    def _registrar_estado(
        self: HousekeepingService,
        estado: dict[str, object],
        item: dict[str, object],
        instante: datetime,
    ) -> None:
        """Adiciona o item ao relatório e persiste no journal."""
        estado["itens"].append(item)  # type: ignore[union-attr]
        dominio = (
            "protegido"
            if item["dominio"] == "protegido"
            else str(item["dominio"])
        )
        estado["_pendentes"].append((dominio, item))  # type: ignore[union-attr]
        if len(estado["_pendentes"]) >= 200:  # type: ignore[arg-type]
            self._flush_pendentes(estado, instante)

    def _flush_pendentes(
        self: HousekeepingService,
        estado: dict[str, object],
        instante: datetime,
    ) -> None:
        """Grava o lote atual de itens do journal em uma transação."""
        pendentes = estado["_pendentes"]
        if not isinstance(pendentes, list) or not pendentes:
            return
        lote = list(pendentes)
        pendentes.clear()
        try:
            self._journal.registrar_itens(
                int(estado["run_id"]), lote, instante
            )
        except Exception:
            self._logger.warning(
                "Housekeeping: falha ao registrar %s itens",
                len(lote),
                exc_info=True,
            )

    def _item(
        self: HousekeepingService,
        entrada: StoreRemovivel | None,
        relativo: str,
        acao: str,
        motivo: str,
        elegivel: bool,
        hash_arquivo: str | None,
    ) -> dict[str, object]:
        """Monta um item de relatório/journal."""
        return {
            "dominio": entrada.dominio if entrada is not None else "protegido",
            "classificacao": (
                entrada.classificacao if entrada is not None else "protegido"
            ),
            "caminho_relativo": relativo,
            "acao": acao,
            "motivo": motivo,
            "elegivel": elegivel,
            "hash_arquivo": hash_arquivo,
        }

    def _montar_relatorio(
        self: HousekeepingService,
        estado: dict[str, object],
        finalizado: datetime,
    ) -> dict[str, object]:
        """Monta o relatório final da execução."""
        return {
            "sucesso": int(estado["falhas"]) == 0,
            "bloqueado": False,
            "dry_run": bool(estado["dry_run"]),
            "automatico": bool(estado["automatico"]),
            "run_id": estado["run_id"],
            "ttl_days": estado["ttl_dias"],
            "iniciado_em": estado["iniciado_em"],
            "finalizado_em": finalizado.isoformat(),
            "total_candidatos": estado["total_candidatos"],
            "removidos": estado["removidos"],
            "preservados": estado["preservados"],
            "falhas": estado["falhas"],
            "elegiveis": estado["elegiveis"],
            "itens": estado["itens"],
            "motivo": None,
        }


__all__ = [
    "JANELA_MINIMA_HORAS",
    "JANELA_PADRAO_HORAS",
    "TTL_MINIMO_DIAS",
    "TTL_PADRAO_DIAS",
    "HousekeepingService",
    "ler_config_persistence",
]
