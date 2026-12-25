"""Retenção específica dos metadados e payloads de ``cache_estado``."""

from __future__ import annotations

import logging
from datetime import datetime

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.housekeeping_config import parse_dt
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.sql import executemany


class CacheEstadoRetention:
    """Calcula e remove metadados de cache vencidos ou órfãos em lotes."""

    def __init__(
        self: CacheEstadoRetention,
        manager: DatabaseManager,
        paths: DataPaths,
        *,
        batch_size: int,
        logger_: logging.Logger,
    ) -> None:
        """Recebe gerenciador, caminhos, tamanho de lote e logger."""
        self._manager = manager
        self._paths = paths
        self._batch_size = max(int(batch_size), 1)
        self._logger = logger_

    def executar(
        self: CacheEstadoRetention, *, corte: datetime, dry_run: bool
    ) -> tuple[int, int]:
        """Retorna ``(candidatos, removidos)`` para o alvo de cache."""
        elegiveis = self._elegiveis(corte)
        if dry_run or not elegiveis:
            return len(elegiveis), 0
        return len(elegiveis), self._remover(elegiveis)

    def _elegiveis(
        self: CacheEstadoRetention, corte: datetime
    ) -> list[tuple[str, str | None]]:
        """Lista chaves vencidas ou com payload ausente/inválido."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT chave, cached_at, payload_relativo "
                "FROM cache_estado ORDER BY chave"
            ).fetchall()
        elegiveis: list[tuple[str, str | None]] = []
        for chave, cached_at, payload_relativo in linhas:
            relativo = (
                str(payload_relativo)
                if payload_relativo is not None
                else None
            )
            if self._vencido(cached_at, corte) or (
                relativo is not None and not self._payload_valido(relativo)
            ):
                elegiveis.append((str(chave), relativo))
        return elegiveis

    def _vencido(self: CacheEstadoRetention, cached_at: object, corte: datetime) -> bool:
        """Indica se o instante de cache é anterior ao corte."""
        instante = parse_dt(cached_at)
        return instante is not None and instante < corte

    def _payload_valido(
        self: CacheEstadoRetention, relativo: str
    ) -> bool:
        """Indica se o payload resolve dentro do cache e existe."""
        raiz = self._paths.cache_dir.resolve()
        try:
            caminho = (raiz / relativo).resolve()
            caminho.relative_to(raiz)
        except (OSError, ValueError):
            return False
        return caminho.exists()

    def _remover(
        self: CacheEstadoRetention,
        elegiveis: list[tuple[str, str | None]],
    ) -> int:
        """Remove metadados e payloads elegíveis em lotes transacionais."""
        total = 0
        for inicio in range(0, len(elegiveis), self._batch_size):
            lote = elegiveis[inicio : inicio + self._batch_size]
            self._remover_lote(lote)
            total += len(lote)
            self._limpar_orfaos([rel for _, rel in lote if rel])
        return total

    def _remover_lote(
        self: CacheEstadoRetention,
        lote: list[tuple[str, str | None]],
    ) -> None:
        """Remove um lote de chaves em transação curta."""
        chaves = [chave for chave, _ in lote]
        with self._manager.write_transaction() as conn:
            executemany(
                conn,
                "DELETE FROM cache_estado WHERE chave = ?",
                ((chave,) for chave in chaves),
            )

    def _limpar_orfaos(
        self: CacheEstadoRetention, relativos: list[str]
    ) -> None:
        """Remove payloads que ficaram sem metadado referenciador."""
        for relativo in set(relativos):
            if not self._payload_valido(relativo):
                continue
            if self._referenciado(relativo):
                continue
            self._remover_payload(relativo)

    def _referenciado(self: CacheEstadoRetention, relativo: str) -> bool:
        """Indica se outro metadado ainda referencia o payload."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT 1 FROM cache_estado WHERE payload_relativo = ? "
                "LIMIT 1",
                (relativo,),
            ).fetchone()
        return linha is not None

    def _remover_payload(
        self: CacheEstadoRetention, relativo: str
    ) -> None:
        """Remove um arquivo de payload órfão dentro do cache."""
        raiz = self._paths.cache_dir.resolve()
        try:
            caminho = (raiz / relativo).resolve()
            caminho.relative_to(raiz)
            if caminho.exists():
                caminho.unlink()
        except (OSError, ValueError):
            self._logger.warning(
                "Retenção: falha ao remover payload órfão de cache"
            )


__all__ = ["CacheEstadoRetention"]
