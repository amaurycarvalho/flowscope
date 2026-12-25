"""Guardrails da retirada das rotinas legadas de runtime (Etapa 7)."""

from __future__ import annotations

from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src" / "flowscope"

_CONSUMIDORES = (
    "presentation/cli.py",
    "presentation/cli_consultas.py",
    "presentation/cli_acoes.py",
    "presentation/mcp_calendario.py",
    "presentation/gui/app_wiring.py",
    "presentation/gui/controller_performance.py",
)

_LEGADOS_PROIBIDOS = (
    "JsonPerformanceSnapshotStore",
    "JsonPerformanceCache",
    "HolidayCache(",
    "JsonFundIdentityStore(",
    "RepositorioTitulosJson(",
    "RepositorioInferenciasJson(",
)


def test_consumidores_nao_instanciam_stores_legados_diretamente() -> None:
    for relativo in _CONSUMIDORES:
        fonte = (_SRC / relativo).read_text(encoding="utf-8")
        for simbolo in _LEGADOS_PROIBIDOS:
            assert simbolo not in fonte, (relativo, simbolo)


def test_importadores_e_equivalencia_ficam_isolados_na_persistencia() -> None:
    raizes_persistencia = _SRC / "infrastructure" / "persistence"
    assert (raizes_persistencia / "performance_importers.py").exists()
    assert (raizes_persistencia / "calendar_importers.py").exists()
    assert (raizes_persistencia / "cache_metadata_importers.py").exists()
    for nome in (
        "performance_equivalence.py",
        "calendar_equivalence.py",
        "cache_metadata_equivalence.py",
    ):
        assert (raizes_persistencia / nome).exists()
