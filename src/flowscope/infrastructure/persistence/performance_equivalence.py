"""Validação de equivalência entre legado JSON e SQLite de Performance.

Compara snapshot (contexto, benchmarks, tickers, retornos, excessos,
observações e flags) e cache (chaves, benchmarks, tickers e valores). Divergência
reprova e bloqueia o cutover do domínio ``performance``.
"""

from __future__ import annotations

import json
from pathlib import Path

from flowscope.application.performance.modelos import (
    PerformanceBenchmark,
    PerformanceCacheKey,
    benchmark_de_dict,
)
from flowscope.application.performance.snapshot import snapshot_de_dict
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.performance_codecs import (
    PerformanceCodec,
)
from flowscope.infrastructure.persistence.performance_importers import (
    chave_de_string,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)


def _ler_json_seguro(path: Path, falhas: list[str]) -> object | None:
    """Lê um arquivo JSON registrando falha de leitura/decodificação."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        falhas.append(f"{path.name}: {exc}")
        return None


_CAMPOS_CONTEXTO: tuple[str, ...] = (
    "schema_version",
    "source",
    "ref_date",
    "period_days",
    "sampling_method",
    "cached_at",
    "default",
    "benchmarks",
    "ticker_types",
)


class PerformanceEquivalenceValidator:
    """Compara snapshot e cache legados de Performance com o banco."""

    def __init__(
        self: PerformanceEquivalenceValidator,
        repo: PerformanceRepository,
        paths: DataPaths,
        *,
        codec: PerformanceCodec | None = None,
    ) -> None:
        """Recebe o repositório, os caminhos e o codec."""
        self._repo = repo
        self._paths = paths
        self._codec = codec or repo.codec
        self._root = Path(paths.legacy_root) / "performance"

    def validar(self: PerformanceEquivalenceValidator) -> EquivalenceReport:
        """Executa as verificações e devolve o relatório consolidado."""
        legacy_snapshot, legacy_cache, falhas, corrompidos = self._ler_legado()
        banco_snapshot = self._repo.ler_snapshot()
        banco_cache = self._repo.listar_cache()
        checks = [
            EquivalenceCheck(
                "performance_leitura",
                not falhas,
                "; ".join(falhas[:5])
                or f"arquivos corrompidos ignorados: {corrompidos}",
            ),
            *self._checks_snapshot(legacy_snapshot, banco_snapshot),
            *self._checks_cache(legacy_cache, banco_cache),
        ]
        return validate_equivalence(checks)

    def _ler_legado(
        self: PerformanceEquivalenceValidator,
    ) -> tuple[
        dict | None,
        dict[str, tuple[PerformanceCacheKey, dict]],
        list[str],
        int,
    ]:
        """Lê snapshot e arquivos de cache legados, reportando problemas."""
        falhas: list[str] = []
        corrompidos = 0
        snapshot: dict | None = None
        caminho_snapshot = self._root / "latest.json"
        if caminho_snapshot.exists():
            dados = _ler_json_seguro(caminho_snapshot, falhas)
            if dados is not None:
                snapshot = snapshot_de_dict(dados)
                if snapshot is None:
                    corrompidos += 1
        cache: dict[str, tuple[PerformanceCacheKey, dict]] = {}
        if self._root.is_dir():
            for path in sorted(self._root.glob("*.json")):
                if path.name == "latest.json":
                    continue
                item = self._ler_cache(path, falhas)
                if item is None:
                    corrompidos += 1
                    continue
                chave, resultado = item
                cache[chave.identidade()] = (chave, resultado)
        return snapshot, cache, falhas, corrompidos

    def _ler_cache(
        self: PerformanceEquivalenceValidator, path: Path, falhas: list[str]
    ) -> tuple[PerformanceCacheKey, dict] | None:
        """Lê um arquivo de cache legado válido."""
        dados = _ler_json_seguro(path, falhas)
        if not isinstance(dados, dict):
            return None
        chave = chave_de_string(dados.get("chave"))
        if chave is None or dados.get("schema_version") != chave.schema_version:
            return None
        resultado = dados.get("resultado")
        if benchmark_de_dict(resultado) is None:
            return None
        return chave, resultado  # type: ignore[return-value]

    def _checks_snapshot(
        self: PerformanceEquivalenceValidator,
        legacy: dict | None,
        banco: dict | None,
    ) -> list[EquivalenceCheck]:
        """Compara contexto e resultados do snapshot."""
        if legacy is None and banco is None:
            return [
                EquivalenceCheck(
                    "performance_snapshot_contexto",
                    True,
                    "sem snapshot legado nem persistido",
                )
            ]
        if legacy is None or banco is None:
            return [
                EquivalenceCheck(
                    "performance_snapshot_contexto",
                    False,
                    f"presença divergente: legado={legacy is not None} "
                    f"banco={banco is not None}",
                )
            ]
        divergencias_contexto = [
            campo
            for campo in _CAMPOS_CONTEXTO
            if legacy.get(campo) != banco.get(campo)
        ]
        return [
            EquivalenceCheck(
                "performance_snapshot_contexto",
                not divergencias_contexto,
                "; ".join(divergencias_contexto)
                or "contexto do snapshot equivalente",
            ),
            self._check_resultados_snapshot(
                legacy.get("results") or {}, banco.get("results") or {}
            ),
        ]

    def _check_resultados_snapshot(
        self: PerformanceEquivalenceValidator,
        legacy: dict,
        banco: dict,
    ) -> EquivalenceCheck:
        """Compara benchmarks e tickers do snapshot por benchmark."""
        falhas: list[str] = []
        for benchmark in sorted(set(legacy) | set(banco)):
            esperado = benchmark_de_dict(legacy.get(benchmark))
            atual = benchmark_de_dict(banco.get(benchmark))
            if esperado != atual:
                falhas.append(f"{benchmark}: resultados divergentes")
        return EquivalenceCheck(
            "performance_snapshot_resultados",
            not falhas,
            "; ".join(falhas[:5]) or "snapshot equivalente",
        )

    def _checks_cache(
        self: PerformanceEquivalenceValidator,
        legacy: dict[str, tuple[PerformanceCacheKey, dict]],
        banco: dict[str, dict[str, object]],
    ) -> list[EquivalenceCheck]:
        """Compara chaves e resultados do cache pré-calculado."""
        chaves_legado = set(legacy)
        chaves_banco = set(banco)
        contagem = EquivalenceCheck(
            "performance_cache_chaves",
            chaves_legado == chaves_banco,
            (
                f"legado={len(chaves_legado)} banco={len(chaves_banco)}; "
                f"faltantes={sorted(chaves_banco - chaves_legado)[:3]} "
                f"extras={sorted(chaves_legado - chaves_banco)[:3]}"
            ),
        )
        falhas: list[str] = []
        for identidade in sorted(chaves_legado & chaves_banco):
            chave, esperado = legacy[identidade]
            obtido = self._repo.obter_cache(chave)
            if self._normalizar(esperado) != self._normalizar(obtido):
                falhas.append(identidade)
        equivalencia = EquivalenceCheck(
            "performance_cache_resultados",
            not falhas,
            "; ".join(falhas[:3]) or "caches equivalentes",
        )
        return [contagem, equivalencia]

    def _normalizar(
        self: PerformanceEquivalenceValidator, resultado: object
    ) -> PerformanceBenchmark | None:
        """Normaliza o resultado para comparação de domínio."""
        if isinstance(resultado, dict):
            return benchmark_de_dict(resultado)
        return None


def validar_performance(
    repo: PerformanceRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio de Performance."""
    return PerformanceEquivalenceValidator(repo, paths).validar()


__all__ = [
    "PerformanceEquivalenceValidator",
    "validar_performance",
]
