"""Montagem dos serviços de migração/cutover automáticos e housekeeping."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_migration import (
    MotoresAnaliticosMigrationService,
)
from flowscope.infrastructure.persistence.bootstrap import PersistenceRuntime
from flowscope.infrastructure.persistence.cache_estado_repository import (
    CacheEstadoRepository,
)
from flowscope.infrastructure.persistence.cache_metadata_migration import (
    CacheMetadataMigrationService,
)
from flowscope.infrastructure.persistence.calendar_migration import (
    CalendarMigrationService,
)
from flowscope.infrastructure.persistence.calendar_repository import (
    CalendarSQLiteRepository,
)
from flowscope.infrastructure.persistence.diagnostico_operacional import (
    DiagnosticoOperacional,
)
from flowscope.infrastructure.persistence.documents_migration import (
    DocumentosNoticiasMigrationService,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.fundamental_migration import (
    FundamentalMigrationService,
)
from flowscope.infrastructure.persistence.fundamental_repository import (
    FundamentalHistoryRepository,
)
from flowscope.infrastructure.persistence.housekeeping_service import (
    HousekeepingService,
)
from flowscope.infrastructure.persistence.integrity_service import (
    IntegrityService,
)
from flowscope.infrastructure.persistence.maintenance_service import (
    MaintenanceService,
)
from flowscope.infrastructure.persistence.mapa_mental_migration import (
    AvaliacoesQualitativasMigrationService,
    MapaMentalMigrationService,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)
from flowscope.infrastructure.persistence.market_migration import (
    MarketMigrationService,
)
from flowscope.infrastructure.persistence.market_repositories import (
    MarketRepository,
)
from flowscope.infrastructure.persistence.migration_automation import (
    construir_orquestrador_migracao,
)
from flowscope.infrastructure.persistence.operations import (
    PersistenceOperations,
)
from flowscope.infrastructure.persistence.performance_migration import (
    PerformanceMigrationService,
)
from flowscope.infrastructure.persistence.performance_repository import (
    PerformanceRepository,
)
from flowscope.infrastructure.persistence.qualitativas_repository import (
    QualitativeEvaluationRepository,
)
from flowscope.infrastructure.persistence.renda_fixa_migration import (
    DireitosObrigacoesMigrationService,
)
from flowscope.infrastructure.persistence.renda_fixa_repository import (
    TitulosSQLiteRepository,
)
from flowscope.infrastructure.persistence.retention_service import (
    RetentionService,
)


@dataclass(frozen=True)
class ServicosMigracao:
    """Serviços de migração, orquestrador automático, housekeeping e operação."""

    market_migration: MarketMigrationService
    fundamental_migration: FundamentalMigrationService
    direitos_obrigacoes_migration: DireitosObrigacoesMigrationService
    motores_analiticos_migration: MotoresAnaliticosMigrationService
    documentos_noticias_migration: DocumentosNoticiasMigrationService
    mapa_mental_migration: MapaMentalMigrationService
    avaliacoes_qualitativas_migration: AvaliacoesQualitativasMigrationService
    performance_migration: PerformanceMigrationService
    calendar_migration: CalendarMigrationService
    cache_metadata_migration: CacheMetadataMigrationService
    migration_orchestrator: object
    housekeeping_service: HousekeepingService
    maintenance_service: MaintenanceService
    integrity_service: IntegrityService
    retention_service: RetentionService
    operational_diagnostics: DiagnosticoOperacional
    persistence_operations: PersistenceOperations


def montar_servicos_migracao(
    persistencia: PersistenceRuntime,
    base: object,
    *,
    app_version: str,
    market_repository: MarketRepository,
    fundamental_repository: FundamentalHistoryRepository,
    titulos_repository: TitulosSQLiteRepository,
    analytics_repository: object,
    analytics_codec: AnalyticsCodec,
    documentos_repository: DocumentsRepository,
    mapa_mental_repository: MindMapRepository,
    qualitative_repository: QualitativeEvaluationRepository,
    performance_repository: PerformanceRepository,
    calendar_repository: CalendarSQLiteRepository,
    cache_metadata_repository: CacheEstadoRepository,
) -> ServicosMigracao:
    """Cria gateways de todos os domínios, o orquestrador e o housekeeping."""
    manager = persistencia.manager
    paths = persistencia.paths
    backup = persistencia.backup
    servicos = {
        "market_migration": MarketMigrationService(
            manager, paths, backup, repo=market_repository,
            app_version=app_version,
        ),
        "fundamental_migration": FundamentalMigrationService(
            manager, paths, backup, repo=fundamental_repository,
            app_version=app_version,
        ),
        "direitos_obrigacoes_migration": DireitosObrigacoesMigrationService(
            manager, paths, backup, repo=titulos_repository,
            app_version=app_version,
        ),
        "motores_analiticos_migration": MotoresAnaliticosMigrationService(
            manager, paths, backup, repo=analytics_repository,
            codec=analytics_codec, app_version=app_version,
        ),
        "documentos_noticias_migration": DocumentosNoticiasMigrationService(
            manager, paths, backup, repo=documentos_repository,
            app_version=app_version,
        ),
        "mapa_mental_migration": MapaMentalMigrationService(
            manager, paths, backup, repo=mapa_mental_repository,
            app_version=app_version,
        ),
        "avaliacoes_qualitativas_migration": (
            AvaliacoesQualitativasMigrationService(
                manager, paths, backup, repo=qualitative_repository,
                app_version=app_version,
            )
        ),
        "performance_migration": PerformanceMigrationService(
            manager, paths, backup, repo=performance_repository,
            app_version=app_version,
        ),
        "calendar_migration": CalendarMigrationService(
            manager, paths, backup, repo=calendar_repository,
            app_version=app_version,
        ),
        "cache_metadata_migration": CacheMetadataMigrationService(
            manager, paths, backup, repo=cache_metadata_repository,
            app_version=app_version,
        ),
    }
    gateways = {
        "mercado": servicos["market_migration"],
        "fundamentos": servicos["fundamental_migration"],
        "direitos_obrigacoes": servicos["direitos_obrigacoes_migration"],
        "motores_analiticos": servicos["motores_analiticos_migration"],
        "documentos_noticias": servicos["documentos_noticias_migration"],
        "mapa_mental": servicos["mapa_mental_migration"],
        "avaliacoes_qualitativas": servicos[
            "avaliacoes_qualitativas_migration"
        ],
        "performance": servicos["performance_migration"],
        "calendario": servicos["calendar_migration"],
        "cache_metadados": servicos["cache_metadata_migration"],
    }
    log = logging.getLogger("flowscope")
    maintenance_service = MaintenanceService(
        manager, paths, backup, logger_=log
    )
    integrity_service = IntegrityService(
        manager,
        paths,
        journal=maintenance_service.journal,
        logger_=log,
    )
    retention_service = RetentionService(manager, paths, logger_=log)
    operational_diagnostics = DiagnosticoOperacional(
        manager, paths, persistencia.diagnostics
    )
    persistence_operations = PersistenceOperations(
        manager,
        paths,
        backup,
        diagnostics=operational_diagnostics,
        maintenance=maintenance_service,
        integrity=integrity_service,
        retention=retention_service,
        logger_=log,
    )
    return ServicosMigracao(
        **servicos,  # type: ignore[arg-type]
        migration_orchestrator=construir_orquestrador_migracao(
            gateways, cache_dir=base, logger=log  # type: ignore[arg-type]
        ),
        housekeeping_service=HousekeepingService(
            manager, paths, gateways, logger_=log
        ),
        maintenance_service=maintenance_service,
        integrity_service=integrity_service,
        retention_service=retention_service,
        operational_diagnostics=operational_diagnostics,
        persistence_operations=persistence_operations,
    )


__all__ = ["ServicosMigracao", "montar_servicos_migracao"]
