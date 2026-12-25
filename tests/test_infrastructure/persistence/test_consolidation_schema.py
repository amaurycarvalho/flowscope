from __future__ import annotations

import pytest

from flowscope.infrastructure.persistence.decimal_inventory import (
    DecimalInventory,
)
from flowscope.infrastructure.persistence.decimal_spec import (
    DecimalFieldSpec,
    DecimalStrategy,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
)
from flowscope.infrastructure.persistence.migrations.definitions import (
    MIGRATION_CALENDAR,
    MIGRATION_CACHE_ESTADO,
    MIGRATION_HOUSEKEEPING,
    MIGRATION_PERFORMANCE_SNAPSHOTS,
    default_migrations,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    MigrationRunner,
)
from flowscope.infrastructure.persistence.performance_decimals import (
    PERFORMANCE_DECIMAL_FIELDS,
    default_performance_inventory,
    verificar_campos_obrigatorios,
)


class TestPerformanceDecimalMatrix:
    def test_todos_campos_de_performance_sao_real_justificado(self):
        inventory = default_performance_inventory()
        verificar_campos_obrigatorios(inventory)
        for spec in PERFORMANCE_DECIMAL_FIELDS:
            assert spec.normalized_strategy() is DecimalStrategy.REAL
            assert spec.source
            assert spec.unit
            assert spec.min_magnitude
            assert spec.max_magnitude
            assert spec.rounding_policy == "none"

    def test_real_sem_justificativa_reprova(self):
        spec = DecimalFieldSpec(
            table="t",
            field="f",
            source="",
            unit="",
            strategy=DecimalStrategy.REAL,
        )
        inventory = DecimalInventory()
        with pytest.raises(PersistenceDecimalError):
            inventory.register(spec)


class TestConsolidationMigrations:
    def test_upgrade_incremental_preserva_dados(self, runtime):
        manager = runtime.manager
        with manager.connection() as conn:
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM schema_migrations"
                ).fetchone()[0]
                == len(default_migrations())
            )
        assert MIGRATION_CALENDAR.version == 15
        assert MIGRATION_CACHE_ESTADO.version == 16
        assert MIGRATION_HOUSEKEEPING.version == 17
        assert MIGRATION_PERFORMANCE_SNAPSHOTS.version == 14

    def test_reexecucao_idempotente(self, runtime):
        runner = MigrationRunner(runtime.manager, default_migrations())
        assert runner.run() == ()

    def test_constraints_e_fks(self, runtime):
        manager = runtime.manager
        now = "2026-01-01T00:00:00+00:00"
        with manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO performance_snapshot "
                "(id, schema_version, source, ref_date, period_days, "
                "sampling_method, cached_at, atualizado_em) "
                "VALUES (1, 1, 'gui', '2026-01-01', 30, 'x', ?, ?)",
                (now, now),
            )
            conn.execute(
                "INSERT INTO performance_snapshot_benchmark "
                "(snapshot_id, benchmark) VALUES (1, 'IFIX')"
            )
            conn.execute(
                "INSERT INTO performance_snapshot_ticker "
                "(snapshot_id, benchmark, ticker, ticker_return, "
                "index_return, excess_pp, observations) "
                "VALUES (1, 'IFIX', 'XPML11', 1.5, 1.0, 0.5, 10)"
            )
        with pytest.raises(PersistenceError):
            with manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO performance_cache_ticker "
                    "(chave, benchmark, ticker, ticker_return, index_return, "
                    "excess_pp, observations) "
                    "VALUES ('ausente', 'IFIX', 'XPML11', 1, 1, 0, 1)"
                )
        with manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO calendario_ano "
                "(year, schema_version, source, atualizado_em) "
                "VALUES (2026, 2, 'ANBIMA', ?)",
                (now,),
            )
            conn.execute(
                "INSERT INTO calendario_feriado "
                "(year, date, weekday, name, source) "
                "VALUES (2026, '2026-01-01', 3, 'Confrat', 'ANBIMA')"
            )
        with manager.write_transaction() as conn:
            conn.execute(
                "DELETE FROM calendario_ano WHERE year = 2026"
            )
        with manager.connection() as conn:
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM calendario_feriado"
                ).fetchone()[0]
                == 0
            )

    def test_indices_atendem_planos_de_consulta(self, runtime):
        planos = {
            "SELECT * FROM performance_snapshot_ticker "
            "WHERE benchmark = 'IFIX' ORDER BY ticker": (
                "ix_performance_snapshot_ticker_benchmark"
            ),
            "SELECT * FROM performance_cache_ticker "
            "WHERE benchmark = 'IFIX' ORDER BY ticker": (
                "ix_performance_cache_ticker_benchmark"
            ),
            "SELECT * FROM calendario_feriado WHERE date = '2026-01-01'": (
                "ix_calendario_feriado_data"
            ),
            "SELECT * FROM cache_estado "
            "WHERE dominio = 'mercado' AND dataset = 'portfolio'": (
                "ix_cache_estado_dominio_dataset"
            ),
            "SELECT * FROM housekeeping_items WHERE run_id = 1": (
                "ix_housekeeping_items_run"
            ),
        }
        with runtime.manager.connection() as conn:
            for consulta, indice in planos.items():
                detalhes = " ".join(
                    str(linha[3])
                    for linha in conn.execute(
                        f"EXPLAIN QUERY PLAN {consulta}"
                    ).fetchall()
                )
                assert indice in detalhes, (consulta, detalhes)

    def test_unicidade_logica_do_cache_de_performance(self, runtime):
        now = "2026-01-01T00:00:00+00:00"
        sql = (
            "INSERT INTO performance_cache "
            "(chave, schema_version, indice, ref_date, period_days, "
            "sampling_method, tickers_key, return_basis, hash_conteudo, "
            "cached_at, atualizado_em) "
            "VALUES (?, 1, 'IFIX', '2026-01-01', 30, 'x', 'A,B', "
            "'total', 'h', ?, ?)"
        )
        with runtime.manager.write_transaction() as conn:
            conn.execute(sql, ("k1", now, now))
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(sql, ("k2", now, now))
