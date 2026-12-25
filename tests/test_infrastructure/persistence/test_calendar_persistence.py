from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from flowscope.application.calendar.config import CalendarConfig
from flowscope.application.calendar.ports import YearHolidays
from flowscope.application.migrar_calendario import MigrarCalendarioUseCase
from flowscope.domain.calendar import Holiday
from flowscope.infrastructure.calendar.cache import HolidayCache
from flowscope.infrastructure.persistence.calendar_equivalence import (
    CalendarEquivalenceValidator,
)
from flowscope.infrastructure.persistence.calendar_gate import (
    GatedCalendarRepository,
)
from flowscope.infrastructure.persistence.calendar_importers import (
    CalendarLegacyImporter,
)
from flowscope.infrastructure.persistence.calendar_migration import (
    CalendarMigrationService,
)
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceCutoverError,
    PersistenceImportError,
)


def _ano(
    year: int = 2026,
    *,
    published: bool = True,
    fetched_at: str = "2026-01-01T00:00:00+00:00",
    ttl: int | None = 3600,
) -> YearHolidays:
    return YearHolidays(
        year=year,
        holidays=(
            (
                Holiday(date=date(year, 1, 1), name="Confraternização"),
                Holiday(date=date(year, 4, 21), name="Tiradentes"),
            )
            if published
            else ()
        ),
        source="ANBIMA",
        source_url="https://example.test/anbima",
        fetched_at=fetched_at,
        ttl_seconds=ttl,
        published=published,
    )


def _repo(runtime, paths, config: CalendarConfig | None = None):
    return CalendarSQLiteRepository(
        runtime.manager, paths, config or CalendarConfig()
    )


def _preparar_legado(base: Path) -> None:
    cache = HolidayCache(cache_dir=base / "calendar")
    cache.write(_ano(2025))
    cache.write(_ano(2026))
    cache.write(_ano(2027, published=False))


class TestCalendarSQLiteRepository:
    def test_ida_e_volta_preserva_proveniencia_e_negativo(
        self, runtime, paths
    ):
        repo = _repo(runtime, paths)
        publicado = _ano(2026)
        negativo = _ano(2027, published=False, ttl=7200)
        assert repo.write(publicado) == publicado
        assert repo.write(negativo) == negativo
        assert repo.read(2026) == publicado
        lido_neg = repo.read(2027)
        assert lido_neg is not None
        assert lido_neg.published is False
        assert lido_neg.holidays == ()
        assert lido_neg.ttl_seconds == 7200
        assert repo.years() == [2026]
        assert repo.anos_persistidos() == [2026, 2027]

    def test_ausencia_versus_marcador_negativo(self, runtime, paths):
        repo = _repo(runtime, paths)
        repo.write(_ano(2027, published=False))
        assert repo.read(2026) is None
        assert repo.read(2027) is not None
        assert repo.read(2027).published is False

    def test_ttl_por_recencia(self, runtime, paths):
        agora = datetime(2026, 6, 1, tzinfo=UTC)
        repo = _repo(
            runtime,
            paths,
            CalendarConfig(
                ttl_corrente_segundos=3600,
                ttl_futuro_segundos=7200,
                ttl_negativo_segundos=600,
            ),
        )
        repo.write(
            _ano(
                2025,
                fetched_at=(agora - timedelta(days=500)).isoformat(),
            )
        )
        assert repo.is_fresh(2025, agora) is True
        repo.write(
            _ano(2026, fetched_at=(agora - timedelta(hours=2)).isoformat())
        )
        assert repo.is_fresh(2026, agora) is False
        repo.write(
            _ano(
                2028,
                published=False,
                fetched_at=(agora - timedelta(hours=2)).isoformat(),
                ttl=None,
            )
        )
        assert repo.is_fresh(2028, agora) is False

    def test_housekeeping_remove_fora_da_janela_protege_e_ignora_corrompido(
        self, runtime, paths
    ):
        repo = _repo(runtime, paths)
        for ano in (2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028):
            repo.write(_ano(ano))
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE calendario_ano SET schema_version = 99 WHERE year = 2022"
            )
        repo.housekeeping(2026, protected_years=(2021,))
        assert repo.anos_persistidos() == [
            2021,
            2022,
            2023,
            2024,
            2025,
            2026,
            2027,
        ]

    def test_leitura_somente_cache_nao_altera_banco(self, runtime, paths):
        repo = _repo(runtime, paths)
        repo.write(_ano(2026))
        with runtime.manager.connection() as conn:
            antes = conn.execute(
                "SELECT COUNT(*) FROM calendario_ano"
            ).fetchone()[0]
        assert repo.read(2026) is not None
        assert repo.years() == [2026]
        assert repo.is_fresh(2026) in (True, False)
        with runtime.manager.connection() as conn:
            depois = conn.execute(
                "SELECT COUNT(*) FROM calendario_ano"
            ).fetchone()[0]
        assert antes == depois

    def test_corrupcao_ignorada(self, runtime, paths):
        repo = _repo(runtime, paths)
        repo.write(_ano(2026))
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE calendario_feriado SET weekday = 99"
            )
        assert repo.read(2026) is None
        assert repo.years() == []

    def test_reutiliza_resultado_fresco_concorrente(self, runtime, paths):
        repo = CalendarSQLiteRepository(
            runtime.manager,
            paths,
            CalendarConfig(),
            now=lambda: datetime(2026, 1, 1, 0, 30, tzinfo=UTC),
            today=lambda: date(2026, 1, 1),
        )
        primeiro = _ano(2026, fetched_at="2026-01-01T00:00:00+00:00")
        segundo = _ano(2026, fetched_at="2026-01-01T01:00:00+00:00")
        repo.write(primeiro)
        resultado = repo.write(segundo, reuse_fresh=True)
        assert resultado == primeiro
        assert repo.read(2026) == primeiro

    def test_gate_seleciona_fonte_ativa(self, runtime, paths, tmp_path):
        class _Gate:
            def __init__(self, source):
                self.source = source

            def active_source(self, domain):
                assert domain == "calendario"
                return self.source

        legacy = HolidayCache(cache_dir=paths.legacy_root / "calendar")
        legacy.write(_ano(2026))
        repo = _repo(runtime, paths)
        gate_legado = GatedCalendarRepository(
            gate=_Gate("legacy"), legacy=legacy, sqlite=repo
        )
        assert gate_legado.read(2026) == _ano(2026)
        assert repo.read(2026) is None
        repo.write(_ano(2025))
        gate_sqlite = GatedCalendarRepository(
            gate=_Gate("sqlite"), legacy=legacy, sqlite=repo
        )
        assert gate_sqlite.read(2025) == _ano(2025)
        assert gate_sqlite.read(2026) is None


class TestCalendarImportEquivalence:
    def test_importa_roundtrip_fiel_e_fonte_intacta(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        arquivos = {
            p: p.read_bytes()
            for p in (paths.legacy_root / "calendar" / "holidays").glob(
                "*.json"
            )
        }
        repo = _repo(runtime, paths)
        relatorios = CalendarLegacyImporter(
            runtime.manager, paths, repo=repo
        ).importar()
        assert len(relatorios) == 1
        assert relatorios[0].status == "completed"
        assert repo.read(2025) == _ano(2025)
        assert repo.read(2026) == _ano(2026)
        assert repo.read(2027) == _ano(2027, published=False)
        assert {
            p: p.read_bytes()
            for p in (paths.legacy_root / "calendar" / "holidays").glob(
                "*.json"
            )
        } == arquivos

    def test_reexecucao_idempotente(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        repo = _repo(runtime, paths)
        importador = CalendarLegacyImporter(
            runtime.manager, paths, repo=repo
        )
        importador.importar()
        relatorios = importador.importar()
        assert all(r.records_ignored >= 1 for r in relatorios)
        assert repo.anos_persistidos() == [2025, 2026, 2027]

    def test_retomada_apos_falha(self, runtime, paths):
        _preparar_legado(paths.legacy_root)

        class _FalhaNaSegunda(CalendarSQLiteRepository):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.chamadas = 0

            def gravar_registro_em(self, conn, data, *, ttl=None):
                self.chamadas += 1
                if self.chamadas == 2:
                    raise PersistenceImportError("falha simulada")
                super().gravar_registro_em(conn, data, ttl=ttl)

        repo = _FalhaNaSegunda(runtime.manager, paths)
        importador = CalendarLegacyImporter(
            runtime.manager, paths, repo=repo
        )
        with pytest.raises(PersistenceImportError):
            importador.importar(batch_size=1)
        assert len(repo.anos_persistidos()) == 1
        importador.importar(batch_size=1)
        assert repo.anos_persistidos() == [2025, 2026, 2027]

    def test_equivalencia_negativo_e_divergencia(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        repo = _repo(runtime, paths)
        CalendarLegacyImporter(runtime.manager, paths, repo=repo).importar()
        assert CalendarEquivalenceValidator(repo, paths).validar().passed
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE calendario_ano SET published = 1 WHERE year = 2027"
            )
        report = CalendarEquivalenceValidator(repo, paths).validar()
        assert not report.passed
        assert any(
            check.name == "calendario_marcadores"
            for check in report.failures
        )


class TestCalendarMigrationGateway:
    def test_cutover_automatico_e_one_way(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        servico = CalendarMigrationService(
            runtime.manager, paths, runtime.backup
        )
        assert servico.active_source() == "legacy"
        servico.importar_legado()
        validacao = servico.validar_equivalencia()
        assert validacao.passed
        cutover = servico.executar_cutover()
        assert cutover["active_source"] == "sqlite"
        assert Path(str(cutover["backup_path"])).exists()
        assert servico.active_source() == "sqlite"
        reexecucao = MigrarCalendarioUseCase(servico).executar()
        assert reexecucao.reexecucao is True
        servico.executar_rollback()
        assert servico.active_source() == "sqlite"

    def test_validacao_reprovada_mantem_legacy(self, runtime, paths):
        _preparar_legado(paths.legacy_root)
        servico = CalendarMigrationService(
            runtime.manager, paths, runtime.backup
        )
        servico.importar_legado()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE calendario_ano SET ttl_seconds = 1 WHERE year = 2026"
            )
        assert not servico.validar_equivalencia().passed
        with pytest.raises(PersistenceCutoverError):
            servico.executar_cutover()
        assert servico.active_source() == "legacy"
