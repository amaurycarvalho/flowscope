"""Validação de equivalência entre calendário JSON legado e SQLite."""

from __future__ import annotations

import json
from pathlib import Path

from flowscope.application.calendar.ports import YearHolidays
from flowscope.infrastructure.calendar.storage import decode_year
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.paths import DataPaths


def _ano_do_caminho(path: Path) -> int | None:
    """Extrai o ano numérico do nome do arquivo."""
    try:
        ano = int(path.stem)
    except (TypeError, ValueError):
        return None
    return ano if ano > 0 else None


def _ler_json(path: Path, falhas: list[str]) -> object | None:
    """Lê um arquivo JSON registrando falha de leitura/decodificação."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        falhas.append(f"{path.name}: {exc}")
        return None


class CalendarEquivalenceValidator:
    """Compara os anos legados do calendário com o SQLite."""

    def __init__(
        self: CalendarEquivalenceValidator,
        repo: CalendarSQLiteRepository,
        paths: DataPaths,
    ) -> None:
        """Recebe o repositório do calendário e os caminhos."""
        self._repo = repo
        self._paths = paths
        self._root = Path(paths.legacy_root) / "calendar" / "holidays"

    def validar(self: CalendarEquivalenceValidator) -> EquivalenceReport:
        """Executa as verificações e devolve o relatório consolidado."""
        legado, falhas, corrompidos = self._ler_legado()
        banco_anos = set(self._repo.anos_persistidos())
        anos_legado = set(legado)
        checks = [
            EquivalenceCheck(
                "calendario_leitura",
                not falhas,
                "; ".join(falhas[:5])
                or f"arquivos corrompidos ignorados: {corrompidos}",
            ),
            EquivalenceCheck(
                "calendario_anos",
                anos_legado == banco_anos,
                f"legado={sorted(anos_legado)} banco={sorted(banco_anos)}",
            ),
            self._check_conteudo(legado),
            self._check_marcadores(legado),
        ]
        return validate_equivalence(checks)

    def _ler_legado(
        self: CalendarEquivalenceValidator,
    ) -> tuple[dict[int, YearHolidays], list[str], int]:
        """Lê todos os arquivos de ano legados válidos."""
        legado: dict[int, YearHolidays] = {}
        falhas: list[str] = []
        corrompidos = 0
        if not self._root.is_dir():
            return legado, falhas, corrompidos
        for path in sorted(self._root.glob("*.json")):
            ano = _ano_do_caminho(path)
            if ano is None:
                corrompidos += 1
                continue
            dados = _ler_json(path, falhas)
            if dados is None:
                corrompidos += 1
                continue
            data = decode_year(dados, ano)
            if data is None:
                corrompidos += 1
                continue
            legado[ano] = data
        return legado, falhas, corrompidos

    def _check_conteudo(
        self: CalendarEquivalenceValidator,
        legado: dict[int, YearHolidays],
    ) -> EquivalenceCheck:
        """Compara proveniência, instantes, TTL e feriados por ano."""
        falhas: list[str] = []
        for ano, esperado in sorted(legado.items()):
            atual = self._repo.read(ano)
            if atual is None:
                falhas.append(f"{ano}: ausente no banco")
                continue
            if not self._equivalentes(esperado, atual):
                falhas.append(f"{ano}: conteúdo divergente")
        return EquivalenceCheck(
            "calendario_conteudo",
            not falhas,
            "; ".join(falhas[:5]) or "anos e feriados equivalentes",
        )

    def _equivalentes(
        self: CalendarEquivalenceValidator,
        esperado: YearHolidays,
        atual: YearHolidays,
    ) -> bool:
        """Compara dois anos campo a campo, sem recalcular."""
        return (
            esperado.year == atual.year
            and esperado.source == atual.source
            and esperado.source_url == atual.source_url
            and esperado.fetched_at == atual.fetched_at
            and esperado.ttl_seconds == atual.ttl_seconds
            and esperado.published == atual.published
            and self._feriados(esperado) == self._feriados(atual)
        )

    def _feriados(
        self: CalendarEquivalenceValidator, data: YearHolidays
    ) -> tuple[tuple[str, str, str], ...]:
        """Normaliza os feriados por data, nome e origem."""
        return tuple(
            sorted(
                (
                    holiday.date.isoformat(),
                    holiday.name,
                    holiday.source,
                )
                for holiday in data.holidays
            )
        )

    def _check_marcadores(
        self: CalendarEquivalenceValidator,
        legado: dict[int, YearHolidays],
    ) -> EquivalenceCheck:
        """Compara marcadores negativos e distinção de ausência."""
        falhas: list[str] = []
        for ano, esperado in sorted(legado.items()):
            atual = self._repo.read(ano)
            if atual is None:
                falhas.append(f"{ano}: ausente")
                continue
            if bool(esperado.published) != bool(atual.published):
                falhas.append(f"{ano}: published divergente")
            if not esperado.published and len(atual.holidays) != 0:
                falhas.append(f"{ano}: marcador negativo com feriados")
        return EquivalenceCheck(
            "calendario_marcadores",
            not falhas,
            "; ".join(falhas[:5]) or "marcadores negativos preservados",
        )


def validar_calendario(
    repo: CalendarSQLiteRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio ``calendario``."""
    return CalendarEquivalenceValidator(repo, paths).validar()


__all__ = [
    "CalendarEquivalenceValidator",
    "validar_calendario",
]
