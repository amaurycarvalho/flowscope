"""Gate de fonte ativa do calendário entre cache JSON legado e SQLite."""

from __future__ import annotations

from datetime import datetime

from flowscope.application.calendar.ports import YearHolidays
from flowscope.domain.persistence import DOMINIO_CALENDARIO


class GatedCalendarRepository:
    """Seleciona cache legado ou SQLite pela fonte ativa do calendário."""

    def __init__(
        self: GatedCalendarRepository,
        *,
        gate: object,
        legacy: object,
        sqlite: object,
    ) -> None:
        """Recebe o gate de cutover, o cache legado e o repositório SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def _ativo(self: GatedCalendarRepository) -> object:
        """Retorna a fonte ativa do domínio ``calendario``."""
        if (
            self._gate.active_source(DOMINIO_CALENDARIO)  # type: ignore[attr-defined]
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy

    def read(self: GatedCalendarRepository, year: int) -> YearHolidays | None:
        """Lê um ano somente da fonte ativa."""
        return self._ativo().read(year)  # type: ignore[attr-defined]

    def years(self: GatedCalendarRepository) -> list[int]:
        """Lista anos da fonte ativa."""
        return list(self._ativo().years())  # type: ignore[attr-defined]

    def is_fresh(
        self: GatedCalendarRepository,
        year: int,
        now: datetime | None = None,
    ) -> bool:
        """Avalia frescor na fonte ativa."""
        return bool(self._ativo().is_fresh(year, now))  # type: ignore[attr-defined]

    def write(
        self: GatedCalendarRepository,
        data: YearHolidays,
        reuse_fresh: bool = True,
    ) -> YearHolidays | None:
        """Grava um ano somente na fonte ativa."""
        return self._ativo().write(data, reuse_fresh=reuse_fresh)  # type: ignore[attr-defined]

    def housekeeping(
        self: GatedCalendarRepository,
        reference_year: int,
        protected_years: tuple[int, ...] = (),
    ) -> None:
        """Executa housekeeping somente na fonte ativa."""
        self._ativo().housekeeping(  # type: ignore[attr-defined]
            reference_year, protected_years
        )

    def __getattr__(self: GatedCalendarRepository, nome: str) -> object:
        """Encaminha atributos auxiliares para a fonte ativa."""
        if nome.startswith("_"):
            raise AttributeError(nome)
        return getattr(self._ativo(), nome)


__all__ = ["GatedCalendarRepository"]
