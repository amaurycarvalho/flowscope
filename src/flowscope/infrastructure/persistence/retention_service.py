"""Retenção declarativa por allowlist de dados transitórios e derivados."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import (
    PersistenceConfig,
    ler_configuracao_persistence,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.retention_cache import (
    CacheEstadoRetention,
)
from flowscope.infrastructure.persistence.sql import (
    executemany,
    fetch_all,
    fetch_one,
)

_LOGGER = logging.getLogger("flowscope")

#: Tamanho padrão dos lotes transacionais de remoção.
TAMANHO_LOTE_PADRAO = 200


@dataclass(frozen=True)
class AlvoRetencao:
    """Declaração de um alvo elegível à retenção."""

    id: str
    descricao: str
    tabela: str
    condicao: str
    pk: str = "id"
    preservacao: str = ""


@dataclass(frozen=True)
class AlvoCustomizado:
    """Alvo com elegibilidade calculada em Python (``cache_estado``)."""

    id: str
    descricao: str
    preservacao: str = ""


#: Allowlist explícita de alvos de retenção. Nada fora dela é removido.
ALVOS_RETENCAO_SQL: tuple[AlvoRetencao, ...] = (
    AlvoRetencao(
        id="import_runs_concluidas",
        descricao="execuções de importação concluídas antigas",
        tabela="import_runs",
        condicao=(
            "status = 'completed' "
            "AND COALESCE(finished_at, started_at) < ? "
            "AND id NOT IN ("
            "SELECT MAX(id) FROM import_runs "
            "GROUP BY domain, dataset, source"
            ")"
        ),
        preservacao=(
            "última execução por (domain, dataset, source), execuções "
            "running e ledger import_items"
        ),
    ),
    AlvoRetencao(
        id="performance_cache_obsoleto",
        descricao="cache de Performance obsoleto",
        tabela="performance_cache",
        pk="chave",
        condicao="COALESCE(atualizado_em, cached_at) < ?",
        preservacao="snapshot corrente de Performance e dados de domínio",
    ),
    AlvoRetencao(
        id="housekeeping_dry_run_antigo",
        descricao="execuções dry-run antigas do housekeeping",
        tabela="housekeeping_runs",
        condicao="dry_run = 1 AND started_at < ?",
        preservacao=(
            "journal real do housekeeping (dry_run = 0) e itens"
        ),
    ),
)

ALVO_CACHE_ESTADO = AlvoCustomizado(
    id="cache_estado_vencido_ou_orfao",
    descricao="metadados de cache vencidos ou órfãos",
    preservacao="payloads referenciados por metadados válidos",
)

#: Ordem determinística dos alvos reportados.
ALVOS_RETENCAO: tuple[AlvoRetencao | AlvoCustomizado, ...] = (
    *ALVOS_RETENCAO_SQL,
    ALVO_CACHE_ESTADO,
)


class RetentionService:
    """Aplica retenção aos alvos da allowlist em lotes transacionais."""

    def __init__(
        self: RetentionService,
        manager: DatabaseManager,
        paths: DataPaths,
        *,
        now: Callable[[], datetime] | None = None,
        logger_: logging.Logger | None = None,
        config_loader: Callable[[DataPaths], PersistenceConfig] | None = None,
        batch_size: int = TAMANHO_LOTE_PADRAO,
    ) -> None:
        """Recebe gerenciador, caminhos e dependências injetáveis."""
        self._manager = manager
        self._paths = paths
        self._now = now or (lambda: datetime.now(UTC))
        self._logger = logger_ or _LOGGER
        self._config_loader = config_loader or ler_configuracao_persistence
        self._batch_size = max(int(batch_size), 1)
        self._cache_estado = CacheEstadoRetention(
            manager,
            paths,
            batch_size=self._batch_size,
            logger_=self._logger,
        )

    def executar(
        self: RetentionService, *, dry_run: bool = False
    ) -> dict[str, object]:
        """Aplica (ou simula) a retenção e devolve o relatório por alvo."""
        configuracao = self._config_loader(self._paths)
        agora = self._now()
        corte = agora - timedelta(
            days=configuracao.operational_retention_days
        )
        relatorios = [
            self._processar_com_falha(alvo, corte=corte, dry_run=dry_run)
            for alvo in ALVOS_RETENCAO
        ]
        falhas = sum(int(item["falhas"]) for item in relatorios)
        total_candidatos = sum(
            int(item["candidatos"]) for item in relatorios
        )
        total_removidos = sum(
            int(item["removidos"]) for item in relatorios
        )
        self._logar_resultado(
            dry_run=dry_run,
            sucesso=falhas == 0,
            total_candidatos=total_candidatos,
            total_removidos=total_removidos,
        )
        return {
            "sucesso": falhas == 0,
            "dry_run": dry_run,
            "dias": configuracao.operational_retention_days,
            "corte": corte.isoformat(),
            "executado_em": agora.isoformat(),
            "total_candidatos": total_candidatos,
            "total_removidos": total_removidos,
            "falhas": falhas,
            "alvos": relatorios,
        }

    def _processar_com_falha(
        self: RetentionService,
        alvo: AlvoRetencao | AlvoCustomizado,
        *,
        corte: datetime,
        dry_run: bool,
    ) -> dict[str, object]:
        """Processa um alvo isolando falhas com log e relatório."""
        try:
            return self._processar_alvo(alvo, corte=corte, dry_run=dry_run)
        except Exception as exc:
            self._logger.error(
                "Falha na retenção do alvo %s: %s",
                alvo.id,
                type(exc).__name__,
            )
            return {
                "id": alvo.id,
                "descricao": alvo.descricao,
                "candidatos": 0,
                "removidos": 0,
                "falhas": 1,
                "erro": str(exc),
            }

    def _processar_alvo(
        self: RetentionService,
        alvo: AlvoRetencao | AlvoCustomizado,
        *,
        corte: datetime,
        dry_run: bool,
    ) -> dict[str, object]:
        """Processa um alvo da allowlist."""
        if isinstance(alvo, AlvoCustomizado):
            candidatos, removidos = self._cache_estado.executar(
                corte=corte, dry_run=dry_run
            )
            return {
                "id": alvo.id,
                "descricao": alvo.descricao,
                "tabela": "cache_estado",
                "preservacao": alvo.preservacao,
                "candidatos": candidatos,
                "removidos": removidos,
                "falhas": 0,
            }
        return self._processar_sql(alvo, corte=corte, dry_run=dry_run)

    def _processar_sql(
        self: RetentionService,
        alvo: AlvoRetencao,
        *,
        corte: datetime,
        dry_run: bool,
    ) -> dict[str, object]:
        """Processa um alvo declarado por SQL."""
        corte_iso = corte.isoformat()
        candidatos = self._contar(alvo, corte_iso)
        removidos = 0
        if not dry_run and candidatos > 0:
            removidos = self._remover_lotes(alvo, corte_iso)
        return {
            "id": alvo.id,
            "descricao": alvo.descricao,
            "tabela": alvo.tabela,
            "preservacao": alvo.preservacao,
            "candidatos": candidatos,
            "removidos": removidos,
            "falhas": 0,
        }

    def _contar(self: RetentionService, alvo: AlvoRetencao, corte: str) -> int:
        """Conta candidatos de um alvo SQL."""
        sql = f"SELECT COUNT(*) FROM {alvo.tabela} WHERE {alvo.condicao}"
        with self._manager.connection() as conn:
            linha = fetch_one(conn, sql, (corte,))
        return int(linha[0]) if linha is not None else 0

    def _remover_lotes(
        self: RetentionService, alvo: AlvoRetencao, corte: str
    ) -> int:
        """Remove candidatos em lotes transacionais até esgotar."""
        total = 0
        while True:
            removidos = self._remover_um_lote(alvo, corte)
            total += removidos
            if removidos < self._batch_size:
                return total

    def _remover_um_lote(
        self: RetentionService, alvo: AlvoRetencao, corte: str
    ) -> int:
        """Seleciona e remove um lote na mesma transação."""
        select_sql = (
            f"SELECT {alvo.pk} FROM {alvo.tabela} "
            f"WHERE {alvo.condicao} LIMIT ?"
        )
        with self._manager.write_transaction() as conn:
            ids = [
                linha[0]
                for linha in fetch_all(
                    conn, select_sql, (corte, self._batch_size)
                )
            ]
            if not ids:
                return 0
            executemany(
                conn,
                f"DELETE FROM {alvo.tabela} WHERE {alvo.pk} = ?",
                ((id_,) for id_ in ids),
            )
        return len(ids)

    def _logar_resultado(
        self: RetentionService,
        *,
        dry_run: bool,
        sucesso: bool,
        total_candidatos: int,
        total_removidos: int,
    ) -> None:
        """Registra o evento de retenção nos níveis da spec."""
        if not sucesso:
            self._logger.error(
                "Retenção concluída com falhas: candidatos=%d removidos=%d",
                total_candidatos,
                total_removidos,
            )
            return
        if dry_run:
            self._logger.info(
                "Retenção simulada: candidatos=%d", total_candidatos
            )
            return
        if total_candidatos == 0:
            self._logger.debug("Retenção: nada a fazer")
            return
        self._logger.info(
            "Retenção concluída: candidatos=%d removidos=%d",
            total_candidatos,
            total_removidos,
        )


__all__ = [
    "ALVOS_RETENCAO",
    "ALVOS_RETENCAO_SQL",
    "ALVO_CACHE_ESTADO",
    "TAMANHO_LOTE_PADRAO",
    "AlvoCustomizado",
    "AlvoRetencao",
    "RetentionService",
]
