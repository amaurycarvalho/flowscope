"""Registro declarativo (allowlist) dos stores removíveis pelo housekeeping."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from flowscope.infrastructure.persistence.analytics_importers import (
    registros_motores_analiticos,
)
from flowscope.infrastructure.persistence.cache_metadata_importers import (
    PREFIXOS_CACHE_METADADOS,
    registros_metadados,
)
from flowscope.infrastructure.persistence.calendar_importers import (
    registros_calendario,
)
from flowscope.infrastructure.persistence.fundamental_importers import (
    registros_fundamento,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord
from flowscope.infrastructure.persistence.mapa_mental_importers import (
    registros_mapa,
    registros_qualitativas,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.performance_importers import (
    registros_cache,
    registros_snapshot,
)
from flowscope.infrastructure.persistence.renda_fixa_importers import (
    registro_direitos,
)

Parser = Callable[[DataPaths, Path], Sequence[ImportRecord]]


@dataclass(frozen=True)
class StoreRemovivel:
    """Um padrão de arquivo legado candidato à remoção após o TTL."""

    id: str
    dominio: str
    classificacao: str
    padrao: str
    dataset: str
    parser: Parser | None = None
    csv_mercado: bool = False


def _parser_performance(paths: DataPaths, path: Path) -> Sequence[ImportRecord]:
    """Seleciona o parser de snapshot ou cache de Performance."""
    if path.name == "latest.json":
        return registros_snapshot(paths, path)
    return registros_cache(paths, path)


def _parser_motores_completo(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Parser dos históricos do motor completo."""
    return registros_motores_analiticos(paths, path, "graham_buffett")


def _parser_motores_simples(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Parser dos históricos do motor simplificado."""
    return registros_motores_analiticos(paths, path, "gb_simple")


#: Allowlist de stores removíveis após cutover/validação/backup/TTL.
#: Nada fora desta lista é candidato à remoção.
STORES_REMOVEIS: tuple[StoreRemovivel, ...] = (
    StoreRemovivel(
        "performance_snapshot",
        "performance",
        "DSP",
        "performance/latest.json",
        "performance_snapshot",
        parser=_parser_performance,
    ),
    StoreRemovivel(
        "performance_cache",
        "performance",
        "DSP",
        "performance/*.json",
        "performance_cache",
        parser=_parser_performance,
    ),
    StoreRemovivel(
        "calendario_anos",
        "calendario",
        "DSP",
        "calendar/holidays/*.json",
        "calendario",
        parser=registros_calendario,
    ),
    *(
        StoreRemovivel(
            f"cache_metadados_{prefixo.rstrip('_')}",
            "cache_metadados",
            "DSP/REV",
            f"{prefixo}*.json",
            "cache_metadados",
            parser=registros_metadados,
        )
        for prefixo in PREFIXOS_CACHE_METADADOS
    ),
    StoreRemovivel(
        "mercado_csv_bruto",
        "mercado",
        "ORIG/DSP",
        "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].csv",
        "cotacoes_csv",
        csv_mercado=True,
    ),
    StoreRemovivel(
        "fundamentos_json",
        "fundamentos",
        "DSP",
        "fundamentos/*.json",
        "fundamentos",
        parser=registros_fundamento,
    ),
    StoreRemovivel(
        "direitos_obrigacoes_json",
        "direitos_obrigacoes",
        "DSP",
        "direitos-obrigacoes/*.json",
        "direitos_obrigacoes",
        parser=registro_direitos,
    ),
    StoreRemovivel(
        "motores_completo_jsonl",
        "motores_analiticos",
        "DSP",
        "fundamental-ratings/*.jsonl",
        "fundamental_ratings",
        parser=_parser_motores_completo,
    ),
    StoreRemovivel(
        "motores_simplificado_jsonl",
        "motores_analiticos",
        "DSP",
        "fundamental-ratings-simple/*.jsonl",
        "fundamental_ratings_simple",
        parser=_parser_motores_simples,
    ),
    StoreRemovivel(
        "mapas_mentais_json",
        "mapa_mental",
        "DSP",
        "mind-maps/*.json",
        "mapas_mentais",
        parser=registros_mapa,
    ),
    StoreRemovivel(
        "qualitativas_json",
        "avaliacoes_qualitativas",
        "DSP",
        "fundamental-qualitative/*.json",
        "avaliacoes_qualitativas",
        parser=registros_qualitativas,
    ),
)

#: Padrões de grupos explicitamente preservados pelo housekeeping.
_EXTENSOES_ORIGINAIS = frozenset({".pdf", ".html", ".htm", ".zip"})
_PREFIXOS_METADADOS = (
    "portfolio_",
    "fundos_listados_",
    "fund_resolution_",
    "fund_classes_",
    "codecvm_",
    "fund_identity_fresh_",
    "index_history_",
    "b3_emprestimos_",
    "fundamentus_",
    "cvm_",
)


def corresponde_allowlist(
    relativo: str, registry: Sequence[StoreRemovivel] = STORES_REMOVEIS
) -> StoreRemovivel | None:
    """Retorna a entrada da allowlist que casa com o caminho relativo."""
    from fnmatch import fnmatch

    for entrada in registry:
        if fnmatch(relativo, entrada.padrao):
            if entrada.padrao == "*.json" and "/" in relativo:
                continue
            return entrada
    return None


def classificar_protegido(
    relativo: str, *, fallback: bool = True
) -> str | None:
    """Classifica um arquivo preservado, ou ``None``.

    Com ``fallback=False``, classifica apenas grupos prioritariamente
    protegidos (configuração, locks, originais, CVM bruta, backups, logs e
    caches REV de provider), avaliados antes da allowlist.
    """
    from pathlib import PurePosixPath

    caminho = PurePosixPath(relativo)
    partes = set(caminho.parts[:-1])
    nome = caminho.name
    grupo = _grupo_prioritario(caminho, partes, nome)
    if grupo is not None:
        return grupo
    if fallback and caminho.suffix.lower() in (
        ".json",
        ".jsonl",
        ".csv",
        ".db",
    ):
        return "fora_allowlist"
    return None


def _grupo_prioritario(
    caminho: object, partes: set[str], nome: str
) -> str | None:
    """Retorna o grupo protegido prioritário do caminho, se houver."""
    grupo = _grupo_estrutural(partes, nome)
    if grupo is not None:
        return grupo
    return _grupo_extensao(caminho, partes, nome)


def _grupo_estrutural(partes: set[str], nome: str) -> str | None:
    """Classifica configuração, locks e pastas protegidas conhecidas."""
    if nome == "config.json" or ".flowscope" in partes:
        return "configuracao"
    if nome.endswith(".lock") or "locks" in partes:
        return "lock"
    for pasta, grupo in (
        ("backups", "backup"),
        ("logs", "log"),
        ("cvm", "cvm_bruta"),
    ):
        if pasta in partes:
            return grupo
    return None


def _grupo_extensao(
    caminho: object, partes: set[str], nome: str
) -> str | None:
    """Classifica originais, pastas e caches REV de providers."""
    sufixo = caminho.suffix.lower()  # type: ignore[attr-defined]
    if sufixo in _EXTENSOES_ORIGINAIS:
        return _grupo_original(partes)
    if "bdr" in partes:
        return "original_bdr"
    if "informe-mensal" in partes:
        return "original_informe"
    if nome.startswith("fundamentus_") and "proventos" in nome:
        return "cache_rev_provider"
    return None


def _grupo_original(partes: set[str]) -> str:
    """Classifica um arquivo original pela pasta de origem."""
    if "bdr" in partes:
        return "original_bdr"
    if "documentos-relevantes" in partes:
        return "original_documental"
    if "informe-mensal" in partes:
        return "original_informe"
    return "original"


__all__ = [
    "STORES_REMOVEIS",
    "StoreRemovivel",
    "classificar_protegido",
    "corresponde_allowlist",
]
