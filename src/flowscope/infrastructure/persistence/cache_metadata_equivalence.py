"""Validação de equivalência dos metadados de frescor legados e SQLite."""

from __future__ import annotations

import json
from pathlib import Path

from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
    separar_meta_payload,
)
from flowscope.infrastructure.persistence.cache_metadata_importers import (
    arquivo_metadata_legado,
)
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_FRESCOR = (
    "fetched_at",
    "revalidated_at",
    "downloaded_at",
    "parser_version",
    "schema_version",
    "ttl_seconds",
    "retention_days",
    "validators",
)


def _normalizar_campo(campo: str, valor: object) -> object:
    """Normaliza um campo de frescor comparável entre legado e banco."""
    if campo == "parser_version":
        return valor or ""
    if campo == "validators":
        return valor or {}
    return valor


def _ler_texto(path: Path, falhas: list[str]) -> str | None:
    """Lê um arquivo registrando falha de leitura."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        falhas.append(f"{path.name}: {exc}")
        return None


class CacheMetadataEquivalenceValidator:
    """Compara metadados de frescor legados com ``cache_estado``."""

    def __init__(
        self: CacheMetadataEquivalenceValidator,
        repo: CacheEstadoRepository,
        paths: DataPaths,
    ) -> None:
        """Recebe o repositório de metadados e os caminhos."""
        self._repo = repo
        self._paths = paths
        self._root = Path(paths.legacy_root)

    def validar(self: CacheMetadataEquivalenceValidator) -> EquivalenceReport:
        """Executa as verificações e devolve o relatório consolidado."""
        legado, falhas, corrompidos = self._ler_legado()
        banco = self._repo.listar()
        chaves_banco = self._repo.listar_chaves()
        checks = [
            EquivalenceCheck(
                "cache_metadados_leitura",
                not falhas,
                "; ".join(falhas[:5])
                or f"arquivos corrompidos ignorados: {corrompidos}",
            ),
            EquivalenceCheck(
                "cache_metadados_chaves",
                set(legado) == chaves_banco,
                (
                    f"legado={len(legado)} banco={len(chaves_banco)}; "
                    f"faltantes={sorted(chaves_banco - set(legado))[:3]} "
                    f"extras={sorted(set(legado) - chaves_banco)[:3]}"
                ),
            ),
            EquivalenceCheck(
                "cache_metadados_integridade",
                set(banco) == chaves_banco,
                (
                    f"registros válidos={len(banco)} chaves={len(chaves_banco)}"
                ),
            ),
            self._check_frescor(legado, banco),
            self._check_payload(legado, banco),
        ]
        return validate_equivalence(checks)

    def _ler_legado(
        self: CacheMetadataEquivalenceValidator,
    ) -> tuple[dict[str, dict[str, object]], list[str], int]:
        """Lê os metadados legados válidos da raiz do cache."""
        legado: dict[str, dict[str, object]] = {}
        falhas: list[str] = []
        corrompidos = 0
        if not self._root.is_dir():
            return legado, falhas, corrompidos
        for path in sorted(self._root.glob("*.json")):
            if not arquivo_metadata_legado(path):
                continue
            texto = _ler_texto(path, falhas)
            if texto is None:
                corrompidos += 1
                continue
            try:
                dados = json.loads(texto)
            except json.JSONDecodeError:
                corrompidos += 1
                continue
            if not isinstance(dados, dict):
                corrompidos += 1
                continue
            legado[path.stem] = dados
        return legado, falhas, corrompidos

    def _check_frescor(
        self: CacheMetadataEquivalenceValidator,
        legado: dict[str, dict[str, object]],
        banco: dict[str, dict[str, object]],
    ) -> EquivalenceCheck:
        """Compara instantes, versões, validadores e políticas."""
        falhas: list[str] = []
        for chave in sorted(set(legado) & set(banco)):
            meta_legado, _ = separar_meta_payload(legado[chave])
            meta_banco, _ = separar_meta_payload(banco[chave])
            if not self._meta_equivalentes(meta_legado, meta_banco):
                falhas.append(chave)
        return EquivalenceCheck(
            "cache_metadados_frescor",
            not falhas,
            "; ".join(falhas[:5]) or "frescor equivalente",
        )

    def _meta_equivalentes(
        self: CacheMetadataEquivalenceValidator,
        legado: dict[str, object],
        banco: dict[str, object],
    ) -> bool:
        """Compara os campos de frescor preservando ausência e defaults."""
        if "cached_at" in legado and legado.get("cached_at") != banco.get(
            "cached_at"
        ):
            return False
        return all(
            _normalizar_campo(campo, legado.get(campo))
            == _normalizar_campo(campo, banco.get(campo))
            for campo in _FRESCOR
        )

    def _check_payload(
        self: CacheMetadataEquivalenceValidator,
        legado: dict[str, dict[str, object]],
        banco: dict[str, dict[str, object]],
    ) -> EquivalenceCheck:
        """Compara o payload preservado em arquivo."""
        falhas: list[str] = []
        for chave in sorted(set(legado) & set(banco)):
            _, payload_legado = separar_meta_payload(legado[chave])
            _, payload_banco = separar_meta_payload(banco[chave])
            if payload_legado != payload_banco:
                falhas.append(chave)
        return EquivalenceCheck(
            "cache_metadados_payload",
            not falhas,
            "; ".join(falhas[:5]) or "payloads preservados em arquivo",
        )


def validar_cache_metadados(
    repo: CacheEstadoRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência de ``cache_metadados``."""
    return CacheMetadataEquivalenceValidator(repo, paths).validar()


__all__ = [
    "CacheMetadataEquivalenceValidator",
    "validar_cache_metadados",
]
