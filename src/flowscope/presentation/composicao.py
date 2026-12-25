"""Composição neutra das dependências compartilhadas do FlowScope.

Concentra, em um único ponto independente de Tk, a montagem do cache, das
aquisições de documentos e notícias, da deduplicação, do grafo de fundamentos,
dos stores e da fábrica de LLM. É consumido pela interface gráfica
(:class:`~flowscope.presentation.gui.app_wiring.WiringMixin`), pelos subcomandos
CLI e pelo servidor MCP, evitando que cada superfície recomponha o mesmo grafo.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from flowscope.application.fundamental_fallback import (
    CompositeFfoProvider,
    CompositeFundamentalProvider,
)
from flowscope.application.fundamental_ports import FundamentalHistoryStore
from flowscope.application.load_portfolio_use_case import LoadIndexPortfolioUseCase
from flowscope.application.operation_guard import OperationGuard
from flowscope.application.performance import AnalyzePerformanceUseCase
from flowscope.application.use_cases import AnalyzeTickersUseCase
from flowscope.domain.cvm import FundIdentity
from flowscope.domain.llm import LLMPort
from flowscope.infrastructure.action_lock import ActionLock, OperacaoEmAndamento
from flowscope.infrastructure.b3.bdr import BdrDividendProvider
from flowscope.infrastructure.b3.client import B3Client
from flowscope.infrastructure.b3.documentos_aquisicao import AquisicaoDocumentos
from flowscope.infrastructure.b3.emprestimos import B3ShortInterestSource
from flowscope.infrastructure.b3.fund_identity_store import JsonFundIdentityStore
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import B3FundosClient
from flowscope.infrastructure.b3.noticias_carga import AquisicaoNoticias
from flowscope.infrastructure.b3.reports_repository import B3ReportsRepository
from flowscope.infrastructure.b3.repository import B3DataRepository
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.calendar import (
    CalendarServices,
    build_calendar_services,
)
from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes
from flowscope.infrastructure.cvm.acionistas import CvmAcionistasSource
from flowscope.infrastructure.cvm.companhias_estrangeiras import (
    CvmCompanhiaEstrangeiraSource,
)
from flowscope.infrastructure.cvm.identity import resolver_identidade
from flowscope.infrastructure.cvm.patrimonio import CvmMonthlyPatrimonioSource
from flowscope.infrastructure.cvm.registro_fundo import CvmRegistroFundoRepository
from flowscope.infrastructure.cvm.renda_fixa_cache import RepositorioTitulosJson
from flowscope.infrastructure.cvm.renda_fixa_inferencias_cache import (
    RepositorioInferenciasJson,
)
from flowscope.infrastructure.fii.b3_fundamental_provider import (
    B3FundamentalDataProvider,
)
from flowscope.infrastructure.fii.b3_fundamental_repository import (
    B3FundamentalRepository,
)
from flowscope.infrastructure.fii.b3_price import B3MarketPriceFromResult
from flowscope.infrastructure.fii.bdr_classification import BdrClassifier
from flowscope.infrastructure.fii.cvm_fund_data_provider import (
    CvmAnnualFundDataProvider,
    CvmIndexadoresProvider,
    CvmPapelCnpjProvider,
    CvmRegistroFundDataProvider,
)
from flowscope.infrastructure.fii.ffo_engine_provider import FFOEngineProvider
from flowscope.infrastructure.fii.ffo_provider import FundamentusProvider
from flowscope.infrastructure.fii.fund_classification import (
    CvmFundClassificationResolver,
)
from flowscope.infrastructure.fii.fundamental_history_store import (
    JsonFundamentalHistoryStore,
)
from flowscope.infrastructure.fii.fundamentus.adapter import (
    FundamentusFundamentalDataProvider,
)
from flowscope.infrastructure.fii.fundamentus.dividend_provider import (
    FundamentusDividendHistoryProvider,
)
from flowscope.infrastructure.fundamental.qualitative_store import (
    JsonQualitativeEvaluationStore,
)
from flowscope.infrastructure.fundamental.rating_store import (
    JsonFundamentalRatingStore,
)
from flowscope.infrastructure.fundamental_simplificado.rating_store import (
    JsonFundamentalSimplificadoStore,
)
from flowscope.infrastructure.guidance_store import JsonGuidanceStore
from flowscope.infrastructure.logging.python_log_adapter import PythonLogAdapter
from flowscope.infrastructure.performance import (
    JsonPerformanceCache,
    JsonPerformanceSnapshotStore,
)
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_gate import (
    GatedFundamentalRatingStore,
    GatedFundamentalSimplificadoStore,
    ResultadoCompletoSQLiteStore,
    ResultadoSimplificadoSQLiteStore,
)
from flowscope.infrastructure.persistence.analytics_migration import (
    MotoresAnaliticosMigrationService,
)
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
)
from flowscope.infrastructure.persistence.bootstrap import (
    PersistenceRuntime,
    initialize_persistence,
)
from flowscope.infrastructure.persistence.cache_estado_gate import (
    GatedCacheMetadataStore,
    LegacyCacheMetadataStore,
)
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
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.diagnostico_operacional import (
    DiagnosticoOperacional,
)
from flowscope.infrastructure.persistence.documents_busca import (
    BuscaTextualSQLite,
)
from flowscope.infrastructure.persistence.documents_composition import (
    montar_aquisicoes_documentos_noticias,
)
from flowscope.infrastructure.persistence.documents_gate import (
    GatedGuidanceStore,
    GatedInferenciasRepository,
    SQLiteGuidanceStore,
    SQLiteInferenciasRepository,
)
from flowscope.infrastructure.persistence.documents_migration import (
    DocumentosNoticiasMigrationService,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.fundamental_gate import (
    GatedFundamentalHistoryStore,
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
from flowscope.infrastructure.persistence.mapa_mental_gate import (
    GatedQualitativeEvaluationStore,
    SQLiteQualitativeEvaluationStore,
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
from flowscope.infrastructure.persistence.migrations.runner import Migration
from flowscope.infrastructure.persistence.operations import (
    PersistenceOperations,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.performance_gate import (
    GatedPerformanceCache,
    GatedPerformanceSnapshotStore,
    SQLitePerformanceCache,
    SQLitePerformanceSnapshotStore,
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
from flowscope.infrastructure.persistence.renda_fixa_gate import (
    GatedTitulosRepository,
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
from flowscope.infrastructure.referencia import (
    registrar_last_fundamentals,
    resolver_data_referencia,
)
from flowscope.presentation.composicao_migracao import (
    montar_servicos_migracao,
)

__all__ = [
    "AdaptadoresDocumentos",
    "AdaptadoresMapaMental",
    "AdaptadoresNoticias",
    "AdaptadoresRendaFixa",
    "Nucleo",
    "executar_housekeeping_automatico",
    "executar_manutencao_automatica",
    "executar_migracao_automatica",
    "montar_adaptadores_documentos",
    "montar_adaptadores_mapa_mental",
    "montar_adaptadores_noticias",
    "montar_adaptadores_renda_fixa",
    "montar_nucleo",
    "registrar_carga_fundamentos",
    "registrar_last_fundamentals",
    "resolvedor_chave_documento",
    "resolver_data_referencia",
    "salvar_preferencias",
]


from flowscope.presentation.composicao_adaptadores import (
    AdaptadoresDocumentos,
    AdaptadoresMapaMental,
    AdaptadoresNoticias,
    AdaptadoresRendaFixa,
    montar_adaptadores_documentos,
    montar_adaptadores_mapa_mental,
    montar_adaptadores_noticias,
    montar_adaptadores_renda_fixa,
    resolvedor_chave_documento,
)


@dataclass(frozen=True)
class Nucleo:
    """Grafo de dependências neutro reusado por GUI, CLI e MCP."""

    cache: CacheManager
    base: Path
    documentos: AdaptadoresDocumentos
    noticias: AdaptadoresNoticias
    mapa_mental: AdaptadoresMapaMental
    renda_fixa: AdaptadoresRendaFixa
    aquisicao_documentos: AquisicaoDocumentos
    aquisicao_noticias: AquisicaoNoticias
    deduplicar_documentos: Callable[[str, object], None]
    deduplicar_noticias: Callable[[object], None]
    repo: B3DataRepository
    calendar: CalendarServices
    guard: OperationGuard
    load_portfolio: LoadIndexPortfolioUseCase
    analyze: AnalyzeTickersUseCase
    b3_fund_repository: B3FundRepository
    b3_fund_identity_store: JsonFundIdentityStore
    cvm_registro_repo: CvmRegistroFundoRepository
    fund_classification_resolver: CvmFundClassificationResolver
    bdr_classifier: BdrClassifier
    fundamental_repo: B3FundamentalRepository
    fundamental_provider: CompositeFundamentalProvider
    fundamental_ffo_provider: CompositeFfoProvider
    fundamental_dividend_provider: FundamentusDividendHistoryProvider
    fundamental_acionistas_provider: CvmAcionistasSource
    fundamental_indexadores_provider: CvmIndexadoresProvider
    fundamental_bdr_provider: BdrDividendProvider
    fundamental_short_interest_provider: B3ShortInterestSource
    history_store: FundamentalHistoryStore
    fundamental_rating_store: GatedFundamentalRatingStore
    fundamental_simplificado_rating_store: GatedFundamentalSimplificadoStore
    fundamental_qualitative_provider: GatedQualitativeEvaluationStore
    performance_cache: GatedPerformanceCache
    performance_snapshot_store: GatedPerformanceSnapshotStore
    performance_repository: PerformanceRepository
    performance_migration: PerformanceMigrationService
    performance_use_case: AnalyzePerformanceUseCase
    guidance_store: JsonGuidanceStore
    llm_factory: Callable[[], LLMPort]
    logger: PythonLogAdapter
    persistence: PersistenceRuntime
    market_repository: MarketRepository
    market_gate: CutoverService
    market_migration: MarketMigrationService
    fundamental_repository: FundamentalHistoryRepository
    titulos_repository: TitulosSQLiteRepository
    analytics_repository: AnalyticsRepository
    analytics_codec: AnalyticsCodec
    fundamental_migration: FundamentalMigrationService
    direitos_obrigacoes_migration: DireitosObrigacoesMigrationService
    motores_analiticos_migration: MotoresAnaliticosMigrationService
    documentos_repository: DocumentsRepository
    documentos_noticias_migration: DocumentosNoticiasMigrationService
    busca_textual: BuscaTextualSQLite
    mapa_mental_repository: MindMapRepository
    mapa_mental_migration: MapaMentalMigrationService
    qualitative_repository: QualitativeEvaluationRepository
    avaliacoes_qualitativas_migration: AvaliacoesQualitativasMigrationService
    calendar_repository: CalendarSQLiteRepository
    calendar_migration: CalendarMigrationService
    cache_metadata_repository: CacheEstadoRepository
    cache_metadata_migration: CacheMetadataMigrationService
    migration_orchestrator: object
    housekeeping_service: HousekeepingService
    maintenance_service: MaintenanceService
    integrity_service: IntegrityService
    retention_service: RetentionService
    operational_diagnostics: DiagnosticoOperacional
    persistence_operations: PersistenceOperations

    @property
    def resolver_fiagro(self: Nucleo) -> Callable[[str], bool]:
        """Indica, por ticker, se o fundo é um FIAGRO."""
        return lambda ticker: self.b3_fund_repository.tipo_fundo(ticker) == "FIAGRO"

    @property
    def resolver_classificacao_fundo(
        self: Nucleo,
    ) -> CvmFundClassificationResolver:
        """Retorna o resolvedor determinístico de classificação de fundos."""
        return self.fund_classification_resolver

    @property
    def resolver_classificacao_bdr(self: Nucleo) -> BdrClassifier:
        """Retorna o validador determinístico de BDRs."""
        return self.bdr_classifier

    @property
    def mercado_factory(self: Nucleo) -> type:
        """Fábrica do ``MarketPricePort`` a partir do resultado da análise."""
        return B3MarketPriceFromResult


def montar_nucleo(
    cache: CacheManager | None = None,
    *,
    data_paths: DataPaths | None = None,
    migrations: Sequence[Migration] | None = None,
) -> Nucleo:
    """Monta o grafo neutro de dependências, sem depender de Tk.

    Inicializa a fundação SQLite no ponto de composição compartilhado por
    GUI, CLI e MCP. Com ``cache`` injetado (testes), os caminhos de
    persistência ficam isolados dentro do mesmo diretório temporário.
    """
    cache_injetado = cache is not None
    cache = cache or CacheManager()
    base = cache.get_cache_dir()
    caminhos = data_paths or (
        DataPaths.for_injected_cache(base)
        if cache_injetado
        else DataPaths.resolve(cache_dir=base)
    )
    from flowscope import __version__

    persistencia = initialize_persistence(
        caminhos,
        app_version=__version__,
        migrations=migrations,
    )
    market_repository = MarketRepository(persistencia.manager)
    market_gate = CutoverService(
        persistencia.manager, persistencia.paths, persistencia.backup
    )
    calendar_repository = CalendarSQLiteRepository(
        persistencia.manager, persistencia.paths
    )
    performance_repository = PerformanceRepository(persistencia.manager)
    cache_metadata_repository = CacheEstadoRepository(
        persistencia.manager, persistencia.paths.cache_dir
    )
    cache.usar_metadata_store(
        GatedCacheMetadataStore(
            gate=market_gate,
            legacy=LegacyCacheMetadataStore(base),
            sqlite=cache_metadata_repository,
        )
    )
    fundamental_repository = FundamentalHistoryRepository(
        persistencia.manager
    )
    titulos_repository = TitulosSQLiteRepository(persistencia.manager)
    titulos_gateado = GatedTitulosRepository(
        gate=market_gate,
        legacy=RepositorioTitulosJson(base),
        sqlite=titulos_repository,
    )
    analytics_codec = AnalyticsCodec()
    analytics_repository = AnalyticsRepository(
        persistencia.manager, codec=analytics_codec
    )
    fundamental_rating_store = GatedFundamentalRatingStore(
        gate=market_gate,
        legacy=JsonFundamentalRatingStore(cache_dir=base),
        sqlite=ResultadoCompletoSQLiteStore(
            analytics_repository, codec=analytics_codec
        ),
    )
    fundamental_simplificado_rating_store = (
        GatedFundamentalSimplificadoStore(
            gate=market_gate,
            legacy=JsonFundamentalSimplificadoStore(cache_dir=base),
            sqlite=ResultadoSimplificadoSQLiteStore(
                analytics_repository, codec=analytics_codec
            ),
        )
    )
    documentos_repository = DocumentsRepository(persistencia.manager)
    documentos = montar_adaptadores_documentos(
        base, repo=documentos_repository, gate=market_gate
    )
    noticias = montar_adaptadores_noticias(
        base, repo=documentos_repository, gate=market_gate
    )
    busca_textual = BuscaTextualSQLite(
        documentos_repository, gate=market_gate
    )
    mapa_mental_repository = MindMapRepository(persistencia.manager)
    qualitative_repository = QualitativeEvaluationRepository(
        persistencia.manager
    )
    mapa_mental = montar_adaptadores_mapa_mental(
        base,
        documentos=documentos,
        noticias=noticias,
        busca_textual=busca_textual,
        repo=mapa_mental_repository,
        gate=market_gate,
    )
    fundamental_qualitative_provider = GatedQualitativeEvaluationStore(
        gate=market_gate,
        legacy=JsonQualitativeEvaluationStore(base),
        sqlite=SQLiteQualitativeEvaluationStore(qualitative_repository),
    )
    calendar = build_calendar_services(
        cache_dir=base,
        repository=calendar_repository,
        gate=market_gate,
    )
    lookup = calendar.lookup
    repo = B3DataRepository(
        B3Client(
            cache=cache,
            business_day=lookup,
            index_port=market_repository,
            gate=market_gate,
        ),
        business_day=lookup,
        quotes_port=market_repository,
        index_port=market_repository,
        gate=market_gate,
    )
    b3_fund_identity_store = JsonFundIdentityStore(base)
    b3_fundos_client = B3FundosClient(
        cache=cache,
        identity_port=market_repository,
        index_port=market_repository,
        gate=market_gate,
    )
    b3_fund_repository = B3FundRepository(
        client=b3_fundos_client,
        identity_store=b3_fund_identity_store,
        identity_port=market_repository,
        gate=market_gate,
        cache=cache,
    )
    cvm_registro_repo = CvmRegistroFundoRepository()
    fund_classification_resolver = CvmFundClassificationResolver(
        registry=cvm_registro_repo,
        fund_repository=b3_fund_repository,
    )
    cvm_companhias_estrangeiras = CvmCompanhiaEstrangeiraSource()
    bdr_classifier = BdrClassifier(
        fund_repository=b3_fund_repository,
        cvm_source=cvm_companhias_estrangeiras,
    )

    def resolver_identidade_fundo(ticker: str) -> FundIdentity | None:
        """Resolve a identidade CVM com o repositório B3 compartilhado."""
        return resolver_identidade(ticker, b3_fund_repository)

    fundamental_repo = B3FundamentalRepository(
        fund_repository=b3_fund_repository,
        reports_repository=B3ReportsRepository(client=b3_fundos_client),
        patrimonio_source=CvmMonthlyPatrimonioSource(),
        proventos_port=market_repository,
        gate=market_gate,
    )
    fundamental_acionistas_provider = CvmAcionistasSource(
        cache=cache,
        resolver_code_cvm=b3_fund_repository.resolver_code_cvm,
    )
    fundamental_dividend_provider = FundamentusDividendHistoryProvider(
        cache=cache,
        proventos_port=market_repository,
        gate=market_gate,
    )
    performance_cache = GatedPerformanceCache(
        gate=market_gate,
        legacy=JsonPerformanceCache(cache_dir=base),
        sqlite=SQLitePerformanceCache(performance_repository),
    )
    performance_snapshot_store = GatedPerformanceSnapshotStore(
        gate=market_gate,
        legacy=JsonPerformanceSnapshotStore(cache_dir=base),
        sqlite=SQLitePerformanceSnapshotStore(performance_repository),
    )
    inferencias_gateadas = GatedInferenciasRepository(
        gate=market_gate,
        legacy=RepositorioInferenciasJson(base),
        sqlite=SQLiteInferenciasRepository(documentos_repository),
    )
    renda_fixa = montar_adaptadores_renda_fixa(
        base,
        cache=cache,
        fund_repository=b3_fund_repository,
        acionistas=fundamental_acionistas_provider,
        catalogo=documentos.catalogo,
        titulos_repositorio=titulos_gateado,
        inferencias_repositorio=inferencias_gateadas,
    )
    aquisicoes = montar_aquisicoes_documentos_noticias(
        base, cache, documentos_repository, market_gate
    )
    aquisicao_documentos = aquisicoes.aquisicao_documentos
    aquisicao_noticias = aquisicoes.aquisicao_noticias
    _dedup_docs = aquisicoes.deduplicar_documentos
    _dedup_noticias = aquisicoes.deduplicar_noticias
    fundamental_provider = CompositeFundamentalProvider(
        [
            FundamentusFundamentalDataProvider(FundamentusProvider(cache=cache)),
            B3FundamentalDataProvider(fundamental_repo),
            CvmAnnualFundDataProvider(resolver=resolver_identidade_fundo),
            CvmPapelCnpjProvider(
                resolver_identidade=(
                    fundamental_acionistas_provider.obter_identidade_papel
                )
            ),
            CvmRegistroFundDataProvider(
                repository=cvm_registro_repo,
                resolver=resolver_identidade_fundo,
            ),
        ]
    )
    servicos_migracao = montar_servicos_migracao(
        persistencia,
        base,
        app_version=__version__,
        market_repository=market_repository,
        fundamental_repository=fundamental_repository,
        titulos_repository=titulos_repository,
        analytics_repository=analytics_repository,
        analytics_codec=analytics_codec,
        documentos_repository=documentos_repository,
        mapa_mental_repository=mapa_mental_repository,
        qualitative_repository=qualitative_repository,
        performance_repository=performance_repository,
        calendar_repository=calendar_repository,
        cache_metadata_repository=cache_metadata_repository,
    )
    return Nucleo(
        cache=cache,
        base=base,
        documentos=documentos,
        noticias=noticias,
        mapa_mental=mapa_mental,
        renda_fixa=renda_fixa,
        aquisicao_documentos=aquisicao_documentos,
        aquisicao_noticias=aquisicao_noticias,
        deduplicar_documentos=_dedup_docs,
        deduplicar_noticias=_dedup_noticias,
        repo=repo,
        calendar=calendar,
        guard=OperationGuard(),
        load_portfolio=LoadIndexPortfolioUseCase(repo),
        analyze=AnalyzeTickersUseCase(repo, business_day=lookup),
        b3_fund_repository=b3_fund_repository,
        b3_fund_identity_store=b3_fund_identity_store,
        cvm_registro_repo=cvm_registro_repo,
        fund_classification_resolver=fund_classification_resolver,
        bdr_classifier=bdr_classifier,
        fundamental_repo=fundamental_repo,
        fundamental_provider=fundamental_provider,
        fundamental_ffo_provider=CompositeFfoProvider(
            [FundamentusProvider(cache=cache), FFOEngineProvider()]
        ),
        fundamental_dividend_provider=fundamental_dividend_provider,
        fundamental_acionistas_provider=fundamental_acionistas_provider,
        fundamental_indexadores_provider=CvmIndexadoresProvider(
            resolver=resolver_identidade_fundo
        ),
        fundamental_bdr_provider=BdrDividendProvider(
            cache=cache,
            fund_repository=b3_fund_repository,
            cvm_source=cvm_companhias_estrangeiras,
            proventos_port=market_repository,
            gate=market_gate,
        ),
        fundamental_short_interest_provider=B3ShortInterestSource(
            cache=cache,
            short_interest_port=market_repository,
            gate=market_gate,
        ),
        history_store=GatedFundamentalHistoryStore(
            gate=market_gate,
            legacy=JsonFundamentalHistoryStore(cache_dir=base),
            sqlite=fundamental_repository,
        ),
        fundamental_rating_store=fundamental_rating_store,
        fundamental_simplificado_rating_store=(
            fundamental_simplificado_rating_store
        ),
        fundamental_qualitative_provider=fundamental_qualitative_provider,
        performance_cache=performance_cache,
        performance_snapshot_store=performance_snapshot_store,
        performance_repository=performance_repository,
        performance_migration=servicos_migracao.performance_migration,
        performance_use_case=AnalyzePerformanceUseCase(
            repo, dividends=fundamental_dividend_provider, business_day=lookup
        ),
        guidance_store=GatedGuidanceStore(
            gate=market_gate,
            legacy=JsonGuidanceStore(cache_dir=base),
            sqlite=SQLiteGuidanceStore(documentos_repository),
        ),
        llm_factory=documentos.llm_factory,
        logger=PythonLogAdapter(logging.getLogger("flowscope")),
        persistence=persistencia,
        market_repository=market_repository,
        market_gate=market_gate,
        market_migration=servicos_migracao.market_migration,
        fundamental_repository=fundamental_repository,
        titulos_repository=titulos_repository,
        analytics_repository=analytics_repository,
        analytics_codec=analytics_codec,
        fundamental_migration=servicos_migracao.fundamental_migration,
        direitos_obrigacoes_migration=servicos_migracao.direitos_obrigacoes_migration,
        motores_analiticos_migration=servicos_migracao.motores_analiticos_migration,
        documentos_repository=documentos_repository,
        documentos_noticias_migration=servicos_migracao.documentos_noticias_migration,
        busca_textual=busca_textual,
        mapa_mental_repository=mapa_mental_repository,
        mapa_mental_migration=servicos_migracao.mapa_mental_migration,
        qualitative_repository=qualitative_repository,
        avaliacoes_qualitativas_migration=servicos_migracao.avaliacoes_qualitativas_migration,
        calendar_repository=calendar_repository,
        calendar_migration=servicos_migracao.calendar_migration,
        cache_metadata_repository=cache_metadata_repository,
        cache_metadata_migration=servicos_migracao.cache_metadata_migration,
        migration_orchestrator=servicos_migracao.migration_orchestrator,
        housekeeping_service=servicos_migracao.housekeeping_service,
        maintenance_service=servicos_migracao.maintenance_service,
        integrity_service=servicos_migracao.integrity_service,
        retention_service=servicos_migracao.retention_service,
        operational_diagnostics=servicos_migracao.operational_diagnostics,
        persistence_operations=servicos_migracao.persistence_operations,
    )


#: Espera máxima, em segundos, para adquirir o lock ao gravar preferências.
_ESPERA_LOCK_CONFIG = 30.0


def salvar_preferencias(config_dir: Path, config_path: Path, data: dict) -> None:
    """Grava as preferências preservando os demais blocos, atômica e sob lock.

    Faz *read-modify-write* do ``config.json``: relê o arquivo e aplica apenas
    as chaves informadas, mantendo blocos geridos por outros módulos (como
    ``llm``). A leitura e a gravação ocorrem sob o lock global de ação e a
    escrita é atômica, de modo que gravações concorrentes (CLI e GUI) não
    percam chaves.
    """
    import json

    lock = ActionLock()
    try:
        lock.adquirir(esperar=_ESPERA_LOCK_CONFIG)
    except OperacaoEmAndamento:
        logging.getLogger("flowscope").warning(
            "Lock de ação indisponível ao gravar preferências; escrevendo atômico"
        )
    try:
        config_dir.mkdir(parents=True, exist_ok=True)
        existente: dict = {}
        if config_path.exists():
            try:
                carregado = json.loads(config_path.read_text(encoding="utf-8"))
                if isinstance(carregado, dict):
                    existente = carregado
            except (json.JSONDecodeError, OSError):
                existente = {}
        existente.update(data)
        _atomic_write_bytes(
            config_path,
            json.dumps(existente, indent=2, default=str).encode("utf-8"),
        )
    except OSError:
        pass
    finally:
        lock.liberar()


def executar_migracao_automatica(
    nucleo: object, *, logger: logging.Logger | None = None
) -> dict[str, object] | None:
    """Executa a migração automática dos domínios no ponto de escrita.

    Tolerante a falhas: registra o erro e devolve o relatório serializado, sem
    interromper a operação de escrita em curso.
    """
    orquestrador = getattr(nucleo, "migration_orchestrator", None)
    if orquestrador is None:
        return None
    log = logger or logging.getLogger("flowscope")
    try:
        relatorio = orquestrador.executar()
    except Exception:
        log.warning(
            "Migração automática falhou ao executar; operação segue no legado",
            exc_info=True,
        )
        return None
    if getattr(relatorio, "bloqueado", False):
        log.info(
            "Migração automática não iniciou: %s",
            getattr(relatorio, "erro", "lock ocupado"),
        )
    dados = relatorio.as_dict()
    if not getattr(relatorio, "bloqueado", False):
        housekeeping = executar_housekeeping_automatico(nucleo, logger=log)
        if housekeeping is not None:
            dados["housekeeping"] = housekeeping
        manutencao = executar_manutencao_automatica(nucleo, logger=log)
        if manutencao is not None:
            dados["manutencao"] = manutencao
    return dados


def executar_manutencao_automatica(
    nucleo: object,
    *,
    escreveu: bool = True,
    logger: logging.Logger | None = None,
) -> dict[str, object] | None:
    """Executa manutenção automática e agenda integridade periódica."""
    log = logger or logging.getLogger("flowscope")
    servico = getattr(nucleo, "maintenance_service", None)
    resultado: dict[str, object] | None = None
    if servico is not None:
        try:
            resultado = servico.manutencao_automatica(escreveu=escreveu)
        except Exception:
            log.warning(
                "Manutenção automática falhou; operação segue normalmente",
                exc_info=True,
            )
    if not escreveu:
        return resultado
    integridade = getattr(nucleo, "integrity_service", None)
    metodo = getattr(
        integridade, "verificar_periodico_em_background", None
    )
    if callable(metodo):
        try:
            metodo()
        except Exception:
            log.warning(
                "Falha ao agendar verificação periódica de integridade",
                exc_info=True,
            )
    return resultado


def executar_housekeeping_automatico(
    nucleo: object, *, logger: logging.Logger | None = None
) -> dict[str, object] | None:
    """Executa o housekeeping automático em background após o cutover."""
    servico = getattr(nucleo, "housekeeping_service", None)
    if servico is None:
        return None
    log = logger or logging.getLogger("flowscope")
    try:
        return servico.executar(
            dry_run=False, espera_lock=0.0, automatico=True
        )
    except Exception:
        log.warning(
            "Housekeeping automático falhou; será retomado depois",
            exc_info=True,
        )
        return None


def registrar_carga_fundamentos(data: date) -> None:
    """Registra o marcador da última carga de fundamentos no ``config.json``."""
    registrar_last_fundamentals(data)


def resolver_data_referencia_seguro() -> date | None:
    """Resolve a data de referência tolerando configuração ilegível."""
    try:
        return resolver_data_referencia()
    except Exception:  # configuração ilegível não deve derrubar o consumidor
        logging.getLogger("flowscope").warning(
            "Falha ao resolver a data de referência", exc_info=True
        )
        return None


#: Espera máxima, em segundos, do lock nas fases de escrita da GUI.
#: A GUI não bloqueia a interface: participa do lock quando ele está livre e,
#: se estiver retido por uma ação da CLI, registra e prossegue.
_ESPERA_LOCK_GUI = 0.0


@contextmanager
def bloqueio_de_escrita(esperar: float = _ESPERA_LOCK_GUI) -> Iterator[None]:
    """Adquire o lock global nas fases de gravação da GUI, liberando ao fim.

    Participa do mesmo lock de ação da CLI, de modo que uma fase de escrita da
    GUI e uma execução da CLI não gravem concorrentemente. Não retém o lock fora
    da fase de escrita.
    """
    lock = ActionLock()
    try:
        lock.adquirir(esperar=esperar)
    except OperacaoEmAndamento:
        logging.getLogger("flowscope").warning(
            "Lock de ação indisponível para a fase de escrita da GUI"
        )
    try:
        yield
    finally:
        lock.liberar()
