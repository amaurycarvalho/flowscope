"""Repositório SQLite do calendário de feriados por ano.

Implementa o mesmo contrato do cache JSON legado (``read``, ``years``,
``is_fresh``, ``write`` e ``housekeeping``), preservando TTL por recência,
proveniência, marcador negativo, retenção de anos e escrita atômica sob lock.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

from flowscope.application.calendar.config import CalendarConfig
from flowscope.application.calendar.ports import YearHolidays
from flowscope.domain.calendar import ORIGEM_ANBIMA, Holiday
from flowscope.infrastructure.action_lock import ActionLock, OperacaoEmAndamento
from flowscope.infrastructure.calendar.housekeeping import (
    RETENCAO_ANOS,
    RETENCAO_FUTURA,
    is_retained,
)
from flowscope.infrastructure.calendar.storage import SCHEMA_VERSION
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.paths import DataPaths

logger = logging.getLogger("flowscope")

_LOCK_WAIT_SECONDS = 5.0


def _parse_datetime(value: object) -> datetime | None:
    """Interpreta um instante ISO tolerando fuso ausente."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _as_utc(now: datetime | None) -> datetime:
    """Normaliza ``now`` para UTC."""
    if now is None:
        return datetime.now(UTC)
    if now.tzinfo is None:
        return now.replace(tzinfo=UTC)
    return now.astimezone(UTC)


def _local_date(now: datetime | None) -> date:
    """Retorna a data local, como no cache legado."""
    if now is None:
        return date.today()
    if now.tzinfo is None:
        return now.date()
    return now.astimezone().date()


def _published(valor: object) -> bool | None:
    """Interpreta a flag ``published`` persistida em 0/1."""
    if isinstance(valor, bool):
        return valor
    if valor in (0, 1):
        return bool(valor)
    return None


class CalendarSQLiteRepository:
    """Persiste anos e feriados do calendário no SQLite."""

    def __init__(
        self: CalendarSQLiteRepository,
        manager: DatabaseManager,
        paths: DataPaths,
        config: CalendarConfig | None = None,
        *,
        lock_path: Path | None = None,
        now: Callable[[], datetime] | None = None,
        today: Callable[[], date] | None = None,
    ) -> None:
        """Recebe gerenciador, caminhos, configuração e relógios."""
        self._manager = manager
        self._paths = paths
        self._config = config or CalendarConfig()
        self._lock_path = lock_path or (
            Path(paths.data_dir) / "locks" / "calendar.lock"
        )
        self._now = now or (lambda: datetime.now(UTC))
        self._today = today or date.today

    @property
    def config(self: CalendarSQLiteRepository) -> CalendarConfig:
        """Retorna a configuração de TTL/retenção do calendário."""
        return self._config

    def read(self: CalendarSQLiteRepository, year: int) -> YearHolidays | None:
        """Lê um ano do SQLite sem criar, alterar ou remover registros."""
        with self._manager.connection() as conn:
            return self._read_em(conn, year)

    def _read_em(
        self: CalendarSQLiteRepository, conn: object, year: int
    ) -> YearHolidays | None:
        """Lê um ano na conexão recebida."""
        linha = conn.execute(  # type: ignore[attr-defined]
            "SELECT schema_version, source, source_url, fetched_at, "
            "ttl_seconds, published FROM calendario_ano WHERE year = ?",
            (year,),
        ).fetchone()
        if linha is None or int(linha[0]) != SCHEMA_VERSION:
            return None
        published = _published(linha[5])
        if published is None:
            return None
        holidays = self._feriados_em(conn, year)
        if holidays is None:
            return None
        ttl = linha[4]
        return YearHolidays(
            year=year,
            holidays=holidays,
            source=str(linha[1]),
            source_url=str(linha[2] or ""),
            fetched_at=str(linha[3] or ""),
            ttl_seconds=(
                ttl
                if isinstance(ttl, int) and not isinstance(ttl, bool)
                else None
            ),
            published=published,
        )

    def _feriados_em(
        self: CalendarSQLiteRepository, conn: object, year: int
    ) -> tuple[Holiday, ...] | None:
        """Carrega os feriados do ano na conexão recebida."""
        try:
            linhas = conn.execute(  # type: ignore[attr-defined]
                "SELECT date, weekday, name, source FROM calendario_feriado "
                "WHERE year = ? ORDER BY date",
                (year,),
            ).fetchall()
        except Exception:  # pragma: no cover - corrupção estrutural
            return None
        holidays: list[Holiday] = []
        for data_iso, weekday, nome, origem in linhas:
            try:
                data = date.fromisoformat(str(data_iso))
                if int(weekday) != data.weekday():
                    return None
            except (TypeError, ValueError):
                return None
            holidays.append(
                Holiday(
                    date=data,
                    name=str(nome),
                    source=str(origem or ORIGEM_ANBIMA),
                )
            )
        return tuple(holidays)

    def years(self: CalendarSQLiteRepository) -> list[int]:
        """Retorna anos com dados publicados e feriados válidos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT year FROM calendario_ano ORDER BY year"
            ).fetchall()
            anos: list[int] = []
            for (year,) in linhas:
                data = self._read_em(conn, int(year))
                if data is not None and data.published and data.holidays:
                    anos.append(int(year))
        return anos

    def anos_persistidos(self: CalendarSQLiteRepository) -> list[int]:
        """Lista todos os anos persistidos, inclusive marcadores negativos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT year FROM calendario_ano ORDER BY year"
            ).fetchall()
        return [int(linha[0]) for linha in linhas]

    def is_fresh(
        self: CalendarSQLiteRepository,
        year: int,
        now: datetime | None = None,
    ) -> bool:
        """Indica se o ano está dentro do TTL por recência."""
        data = self.read(year)
        if data is None:
            return False
        current_date = _local_date(now)
        if data.published and year < current_date.year:
            return True
        fetched = _parse_datetime(data.fetched_at)
        if fetched is None:
            return False
        current = _as_utc(now)
        return (current - fetched).total_seconds() < self._ttl(data, current_date)

    def _ttl(
        self: CalendarSQLiteRepository, data: YearHolidays, current: date
    ) -> int:
        """Resolve o TTL aplicável ao ano conforme estado e recência."""
        if data.ttl_seconds is not None:
            return data.ttl_seconds
        if data.published:
            if data.year > current.year:
                return self._config.ttl_futuro_segundos
            return self._config.ttl_corrente_segundos
        return self._config.ttl_negativo_segundos

    def write(
        self: CalendarSQLiteRepository,
        data: YearHolidays,
        reuse_fresh: bool = True,
    ) -> YearHolidays | None:
        """Grava um ano de forma atômica, reutilizando resultado concorrente."""
        lock = ActionLock(caminho=self._lock_path)
        try:
            lock.adquirir(esperar=_LOCK_WAIT_SECONDS)
        except OperacaoEmAndamento:
            return self.read(data.year)
        try:
            return self._write_bloqueado(data, reuse_fresh=reuse_fresh)
        finally:
            lock.liberar()

    def _write_bloqueado(
        self: CalendarSQLiteRepository,
        data: YearHolidays,
        *,
        reuse_fresh: bool,
    ) -> YearHolidays | None:
        """Executa a escrita sob o lock já adquirido."""
        with self._manager.write_transaction() as conn:
            existing = self._read_em(conn, data.year)
            if (
                reuse_fresh
                and existing is not None
                and self._fresh_de(existing, self._now())
                and existing.fetched_at != data.fetched_at
                and (existing.published or not data.published)
            ):
                return existing
            ttl = (
                data.ttl_seconds
                if data.ttl_seconds is not None
                else self._ttl(data, self._today())
            )
            self.gravar_registro_em(conn, data, ttl=ttl)
            return data

    def gravar_registro_em(
        self: CalendarSQLiteRepository,
        conn: object,
        data: YearHolidays,
        *,
        ttl: int | None = None,
    ) -> None:
        """Grava um ano e seus feriados na transação recebida."""
        ttl_efetivo = data.ttl_seconds if ttl is None else ttl
        agora = self._now().isoformat()
        conn.execute(  # type: ignore[attr-defined]
            "DELETE FROM calendario_ano WHERE year = ?", (data.year,)
        )
        conn.execute(  # type: ignore[attr-defined]
            "INSERT INTO calendario_ano "
            "(year, schema_version, source, source_url, fetched_at, "
            "ttl_seconds, published, atualizado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                data.year,
                SCHEMA_VERSION,
                data.source,
                data.source_url,
                data.fetched_at,
                ttl_efetivo,
                1 if data.published else 0,
                agora,
            ),
        )
        conn.executemany(  # type: ignore[attr-defined]
            "INSERT INTO calendario_feriado "
            "(year, date, weekday, name, source) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (
                    data.year,
                    holiday.date.isoformat(),
                    holiday.date.weekday(),
                    holiday.name,
                    holiday.source,
                )
                for holiday in data.holidays
            ],
        )

    def _fresh_de(
        self: CalendarSQLiteRepository, data: YearHolidays, now: datetime
    ) -> bool:
        """Avalia frescor de um registro já lido, sem abrir nova conexão."""
        current_date = _local_date(now)
        if data.published and data.year < current_date.year:
            return True
        fetched = _parse_datetime(data.fetched_at)
        if fetched is None:
            return False
        return (now - fetched).total_seconds() < self._ttl(data, current_date)

    def housekeeping(
        self: CalendarSQLiteRepository,
        reference_year: int,
        protected_years: tuple[int, ...] = (),
    ) -> None:
        """Remove anos fora de ``[ref-3, ref+1]`` sob lock dedicado."""
        lock = ActionLock(caminho=self._lock_path)
        try:
            lock.adquirir(esperar=_LOCK_WAIT_SECONDS)
        except OperacaoEmAndamento:
            return
        try:
            self._remover_anos(reference_year, protected_years)
        finally:
            lock.liberar()

    def _remover_anos(
        self: CalendarSQLiteRepository,
        reference_year: int,
        protected_years: tuple[int, ...],
    ) -> None:
        """Remove registros de anos fora da janela, ignorando inválidos."""
        protegidos = set(protected_years)
        with self._manager.write_transaction() as conn:
            linhas = conn.execute(
                "SELECT year FROM calendario_ano"
            ).fetchall()
            for (year,) in linhas:
                ano = int(year)
                if ano in protegidos or is_retained(
                    ano,
                    reference_year,
                    RETENCAO_ANOS,
                    RETENCAO_FUTURA,
                ):
                    continue
                if self._read_em(conn, ano) is None:
                    logger.warning(
                        "Ignorando registro de calendário corrompido: %s", ano
                    )
                    continue
                conn.execute(
                    "DELETE FROM calendario_ano WHERE year = ?", (ano,)
                )


__all__ = ["CalendarSQLiteRepository"]
