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

from flowscope.application.document_preview import ExtracaoTexto
from flowscope.application.document_text_port import DocumentTextStore
from flowscope.application.documentos.catalogo import (
    ConsultarCatalogoUseCase,
    chave_documento,
)
from flowscope.application.documentos.document_guidance import GuidanceService
from flowscope.application.documentos.document_summary import DocumentSummaryService
from flowscope.application.fundamental_fallback import (
    CompositeFfoProvider,
    CompositeFundamentalProvider,
)
from flowscope.application.fundamental_ports import FundamentalHistoryStore
from flowscope.application.load_portfolio_use_case import LoadIndexPortfolioUseCase
from flowscope.application.mapa_mental.atualizar import AtualizarMapaMentalUseCase
from flowscope.application.mapa_mental.fontes import ColetorFontesMapa
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.application.noticias.catalogo import ConsultarCatalogoNoticiasUseCase
from flowscope.application.operation_guard import OperationGuard
from flowscope.application.performance import AnalyzePerformanceUseCase
from flowscope.application.renda_fixa import (
    AquisicaoTitulos,
    ConsultarTitulosUseCase,
    InferirDireitosObrigacoesUseCase,
)
from flowscope.application.use_cases import AnalyzeTickersUseCase
from flowscope.domain.cvm import FundIdentity
from flowscope.domain.documents import DocumentoArquivo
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
from flowscope.infrastructure.b3.noticias_catalogo import NoticiasCatalog
from flowscope.infrastructure.b3.noticias_index import NoticiasIndexStore
from flowscope.infrastructure.b3.noticias_shards import (
    NoticiasSummaryStore,
    NoticiasTextStore,
)
from flowscope.infrastructure.b3.noticias_vinculo import baixar_conteudo_vinculado
from flowscope.infrastructure.b3.renda_fixa_documentos import (
    criar_listador_documentos,
)
from flowscope.infrastructure.b3.reports_repository import B3ReportsRepository
from flowscope.infrastructure.b3.repository import B3DataRepository
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.calendar import (
    CalendarServices,
    build_calendar_services,
)
from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes
from flowscope.infrastructure.content_hashes import (
    hash_de_caminho,
)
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
from flowscope.infrastructure.cvm.renda_fixa_source import CvmTitulosSource
from flowscope.infrastructure.document_catalog import DocumentCatalog
from flowscope.infrastructure.document_summaries import JsonDocumentSummaryStore
from flowscope.infrastructure.document_texts import JsonDocumentTextStore
from flowscope.infrastructure.feature_flags import feature_flag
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
from flowscope.infrastructure.fii.guidance_extraction import extrair_guidance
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
from flowscope.infrastructure.llm.config import llm_configurada, load_llm_config
from flowscope.infrastructure.llm.config_adapter import InfrastructureLLMConfig
from flowscope.infrastructure.llm.factory import create_llm_provider
from flowscope.infrastructure.logging.python_log_adapter import PythonLogAdapter
from flowscope.infrastructure.mind_map_store import JsonMindMapStore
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
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.documents_busca import (
    BuscaTextualSQLite,
)
from flowscope.infrastructure.persistence.documents_composition import (
    montar_aquisicoes_documentos_noticias,
    resolvedor_chave_gateado,
)
from flowscope.infrastructure.persistence.documents_gate import (
    GatedDocumentSummaryStore,
    GatedDocumentTextStore,
    GatedGuidanceStore,
    GatedInferenciasRepository,
    GatedNoticiasIndexStore,
    SQLiteDocumentSummaryStore,
    SQLiteDocumentTextStore,
    SQLiteGuidanceStore,
    SQLiteInferenciasRepository,
    SQLiteNoticiasIndexStore,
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
from flowscope.infrastructure.persistence.mapa_mental_gate import (
    GatedMindMapStore,
    GatedQualitativeEvaluationStore,
    SQLiteMindMapStore,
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
from flowscope.infrastructure.persistence.paths import DataPaths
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
from flowscope.infrastructure.referencia import (
    registrar_last_fundamentals,
    resolver_data_referencia,
)

__all__ = [
    "AdaptadoresDocumentos",
    "AdaptadoresMapaMental",
    "AdaptadoresNoticias",
    "AdaptadoresRendaFixa",
    "Nucleo",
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


@dataclass(frozen=True)
class AdaptadoresDocumentos:
    """Adaptadores e serviços da fatia de Documentos."""

    catalogo: DocumentCatalog
    catalogo_use_case: ConsultarCatalogoUseCase
    summary_service: DocumentSummaryService
    text_store: DocumentTextStore
    guidance_service: GuidanceService
    guidance_paths: Callable[[object], list[Path]]
    llm_factory: Callable[[], LLMPort]
    llm_available: Callable[[], bool]
    context_window_provider: Callable[[], int]
    cache_support_provider: Callable[[], bool]
    token_counter_provider: Callable[[], Callable[[str], int] | None]


@dataclass(frozen=True)
class AdaptadoresNoticias:
    """Adaptadores e serviços da fatia de Notícias."""

    catalogo: NoticiasCatalog
    catalogo_use_case: ConsultarCatalogoNoticiasUseCase
    summary_service: DocumentSummaryService
    text_store: DocumentTextStore
    baixar_vinculo: Callable[..., ExtracaoTexto | None]
    llm_factory: Callable[[], LLMPort]
    llm_available: Callable[[], bool]


@dataclass(frozen=True)
class AdaptadoresMapaMental:
    """Store, coletor e caso de uso do mapa mental por ticker."""

    store: MindMapStore
    coletor: ColetorFontesMapa
    atualizar: AtualizarMapaMentalUseCase
    llm_factory: Callable[[], LLMPort]
    llm_available: Callable[[], bool]
    paths: Callable[[], list[Path]]


@dataclass(frozen=True)
class AdaptadoresRendaFixa:
    """Adaptadores, casos de uso e caminhos dos títulos de renda fixa."""

    aquisicao: AquisicaoTitulos
    consulta: ConsultarTitulosUseCase
    inferencias: object
    inferencia: InferirDireitosObrigacoesUseCase
    paths: Callable[[list[str]], list[Path]]


def resolvedor_chave_documento(base: Path) -> Callable[[DocumentoArquivo], str]:
    """Resolve a chave de conteúdo (hash) de um documento na raiz de cache.

    Usa o hash SHA-256 registrado pela deduplicação do ticker; sem hash, cai
    para o caminho relativo do documento.
    """

    def chave(arquivo: DocumentoArquivo) -> str:
        relativo = chave_documento(arquivo.caminho, base)
        return hash_de_caminho(base, arquivo.ticker, relativo) or relativo

    return chave


def montar_adaptadores_documentos(
    cache_dir: Path | None = None,
    *,
    repo: DocumentsRepository | None = None,
    gate: object | None = None,
) -> AdaptadoresDocumentos:
    """Monta o grafo de dependências da fatia de Documentos.

    Ponto de composição: é o único lugar que combina adaptadores de
    infraestrutura com portas de aplicação para os documentos. Com ``repo`` e
    ``gate``, os stores são gateados pela fonte ativa do domínio.
    """
    base = Path(cache_dir) if cache_dir is not None else CacheManager().get_cache_dir()
    legacy_summary = JsonDocumentSummaryStore(cache_dir=base)
    legacy_text = JsonDocumentTextStore(cache_dir=base)
    legacy_guidance = JsonGuidanceStore(cache_dir=base)
    if repo is not None and gate is not None:
        summary_store = GatedDocumentSummaryStore(
            gate=gate,
            legacy=legacy_summary,
            sqlite=SQLiteDocumentSummaryStore(repo),
        )
        text_store = GatedDocumentTextStore(
            gate=gate,
            legacy=legacy_text,
            sqlite=SQLiteDocumentTextStore(repo),
        )
        guidance_store = GatedGuidanceStore(
            gate=gate,
            legacy=legacy_guidance,
            sqlite=SQLiteGuidanceStore(repo),
        )
        chave_rg = resolvedor_chave_gateado(base, gate, repo)
    else:
        summary_store = legacy_summary
        text_store = legacy_text
        guidance_store = legacy_guidance
        chave_rg = resolvedor_chave_documento(base)
    catalogo = DocumentCatalog(
        cache_dir=base,
        summary_store=summary_store,
        text_store=text_store,
        repo=repo,
        gate=gate,
    )
    porta_llm = InfrastructureLLMConfig()
    llm_factory: Callable[[], LLMPort] = lambda: create_llm_provider(
        load_llm_config()
    )
    return AdaptadoresDocumentos(
        catalogo=catalogo,
        catalogo_use_case=ConsultarCatalogoUseCase(catalogo),
        summary_service=DocumentSummaryService(
            summary_store,
            base,
            llm_factory=llm_factory,
            llm_available=llm_configurada,
        ),
        text_store=text_store,
        guidance_service=GuidanceService(
            guidance_store,
            llm_factory=llm_factory,
            llm_available=llm_configurada,
            extrator=extrair_guidance,
            chave_rg=chave_rg,
        ),
        guidance_paths=lambda tickers: [
            guidance_store.caminho(ticker) for ticker in tickers
        ],
        llm_factory=llm_factory,
        llm_available=llm_configurada,
        context_window_provider=lambda: porta_llm.context_window(
            load_llm_config()
        ),
        cache_support_provider=lambda: porta_llm.cache_suportado(
            load_llm_config()
        ),
        token_counter_provider=lambda: porta_llm.token_counter(
            load_llm_config()
        ),
    )


def montar_adaptadores_noticias(
    cache_dir: Path | None = None,
    *,
    repo: DocumentsRepository | None = None,
    gate: object | None = None,
) -> AdaptadoresNoticias:
    """Monta o grafo de dependências da fatia de Notícias.

    Ponto de composição: é o único lugar que combina adaptadores de
    infraestrutura com portas de aplicação para as notícias. Com ``repo`` e
    ``gate``, os stores são gateados pela fonte ativa do domínio.
    """
    base = Path(cache_dir) if cache_dir is not None else CacheManager().get_cache_dir()
    legacy_index = NoticiasIndexStore(cache_dir=base)
    legacy_summary = NoticiasSummaryStore(cache_dir=base)
    legacy_text = NoticiasTextStore(cache_dir=base)
    if repo is not None and gate is not None:
        index_store = GatedNoticiasIndexStore(
            gate=gate,
            legacy=legacy_index,
            sqlite=SQLiteNoticiasIndexStore(repo, base),
        )
        summary_store = GatedDocumentSummaryStore(
            gate=gate,
            legacy=legacy_summary,
            sqlite=SQLiteDocumentSummaryStore(repo),
        )
        text_store = GatedDocumentTextStore(
            gate=gate,
            legacy=legacy_text,
            sqlite=SQLiteDocumentTextStore(repo),
        )
    else:
        index_store = legacy_index
        summary_store = legacy_summary
        text_store = legacy_text
    catalogo = NoticiasCatalog(
        cache_dir=base,
        index_store=index_store,
        summary_store=summary_store,
        text_store=text_store,
    )
    llm_factory: Callable[[], LLMPort] = lambda: create_llm_provider(
        load_llm_config()
    )
    return AdaptadoresNoticias(
        catalogo=catalogo,
        catalogo_use_case=ConsultarCatalogoNoticiasUseCase(catalogo),
        summary_service=DocumentSummaryService(
            summary_store,
            base,
            llm_factory=llm_factory,
            llm_available=llm_configurada,
        ),
        text_store=text_store,
        baixar_vinculo=baixar_conteudo_vinculado,
        llm_factory=llm_factory,
        llm_available=llm_configurada,
    )


def montar_adaptadores_mapa_mental(
    cache_dir: Path | None = None,
    *,
    documentos: AdaptadoresDocumentos | None = None,
    noticias: AdaptadoresNoticias | None = None,
    busca_textual: object | None = None,
    repo: MindMapRepository | None = None,
    gate: object | None = None,
) -> AdaptadoresMapaMental:
    """Monta o grafo de dependências da fatia de Mapa Mental.

    Com ``repo`` e ``gate``, o store é gateado pela fonte ativa do domínio
    ``mapa_mental``; sem eles, mantém o store JSON legado.
    """
    base = Path(cache_dir) if cache_dir is not None else CacheManager().get_cache_dir()
    documentos = documentos or montar_adaptadores_documentos(base)
    noticias = noticias or montar_adaptadores_noticias(base)
    legacy = JsonMindMapStore(cache_dir=base)
    store: MindMapStore = legacy
    if repo is not None and gate is not None:
        store = GatedMindMapStore(
            gate=gate,
            legacy=legacy,
            sqlite=SQLiteMindMapStore(repo),
        )
    coletor = ColetorFontesMapa(
        consultar_catalogo=documentos.catalogo_use_case,
        base_dir=documentos.catalogo.base_dir,
        text_store=documentos.text_store,
        noticias_catalogo=noticias.catalogo,
        noticias_text_store=noticias.text_store,
        busca_textual=busca_textual,
    )
    atualizar = AtualizarMapaMentalUseCase(
        store,
        coletor,
        llm_factory=documentos.llm_factory,
        llm_available=documentos.llm_available,
        modelo_provider=lambda: str(load_llm_config().get("model", "") or ""),
    )
    return AdaptadoresMapaMental(
        store=store,
        coletor=coletor,
        atualizar=atualizar,
        llm_factory=documentos.llm_factory,
        llm_available=documentos.llm_available,
        paths=store.paths,
    )


def montar_adaptadores_renda_fixa(
    cache_dir: Path | None = None,
    *,
    cache: CacheManager | None = None,
    fund_repository: B3FundRepository | None = None,
    acionistas: CvmAcionistasSource | None = None,
    catalogo: DocumentCatalog | None = None,
    titulos_repositorio: object | None = None,
    inferencias_repositorio: object | None = None,
) -> AdaptadoresRendaFixa:
    """Monta o grafo de aquisição, consulta e inferência dos títulos."""
    gerenciador = cache or CacheManager(cache_dir=cache_dir)
    base = Path(cache_dir) if cache_dir is not None else gerenciador.get_cache_dir()
    repositorio = titulos_repositorio or RepositorioTitulosJson(base)
    inferencias = inferencias_repositorio or RepositorioInferenciasJson(base)
    consulta = ConsultarTitulosUseCase(repositorio)
    catalogo = catalogo or DocumentCatalog(cache_dir=base)
    fonte = CvmTitulosSource(
        enriquecer_securit=feature_flag(
            "renda_fixa.enriquecer_securit", True
        )
    )
    acionistas = acionistas or CvmAcionistasSource(cache=gerenciador)
    fundos = fund_repository or B3FundRepository(
        identity_store=JsonFundIdentityStore(base)
    )

    def resolver(ticker: str, reference_date: date) -> tuple[str, str] | None:
        """Resolve o CNPJ e o tipo do ativo do ticker."""
        identidade = resolver_identidade(ticker, fundos)
        if identidade is not None:
            return identidade.cnpj_fundo_classe, "fii"
        cnpj = acionistas.obter_cnpj(ticker, reference_date)
        return (cnpj, "acao") if cnpj else None

    def paths(tickers: list[str]) -> list[Path]:
        """Resolve os arquivos de cache para a assinatura do estado."""
        caminhos = []
        for ticker in tickers:
            for resolver_caminho in (
                repositorio.caminho,
                inferencias.caminho,
            ):
                try:
                    caminhos.append(resolver_caminho(ticker))
                except ValueError:
                    continue
        return caminhos

    inferencia = InferirDireitosObrigacoesUseCase(
        catalogo,
        repositorio,
        inferencias,
        llm_factory=lambda: create_llm_provider(load_llm_config()),
        llm_available=llm_configurada,
        flag_habilitada=lambda: feature_flag(
            "renda_fixa.inferir_no_resumo", False
        ),
        base_dir=base,
    )

    return AdaptadoresRendaFixa(
        aquisicao=AquisicaoTitulos(
            repositorio,
            fonte,
            resolver,
            criar_listador_documentos(B3FundosClient(cache=gerenciador)),
        ),
        consulta=consulta,
        inferencias=inferencias,
        inferencia=inferencia,
        paths=paths,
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
    performance_cache: JsonPerformanceCache
    performance_snapshot_store: JsonPerformanceSnapshotStore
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
    calendar = build_calendar_services(cache_dir=base)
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
    performance_cache = JsonPerformanceCache(cache_dir=base)
    performance_snapshot_store = JsonPerformanceSnapshotStore(cache_dir=base)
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
        market_migration=MarketMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=market_repository,
            app_version=__version__,
        ),
        fundamental_repository=fundamental_repository,
        titulos_repository=titulos_repository,
        analytics_repository=analytics_repository,
        analytics_codec=analytics_codec,
        fundamental_migration=FundamentalMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=fundamental_repository,
            app_version=__version__,
        ),
        direitos_obrigacoes_migration=DireitosObrigacoesMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=titulos_repository,
            app_version=__version__,
        ),
        motores_analiticos_migration=MotoresAnaliticosMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=analytics_repository,
            codec=analytics_codec,
            app_version=__version__,
        ),
        documentos_repository=documentos_repository,
        documentos_noticias_migration=DocumentosNoticiasMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=documentos_repository,
            app_version=__version__,
        ),
        busca_textual=busca_textual,
        mapa_mental_repository=mapa_mental_repository,
        mapa_mental_migration=MapaMentalMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=mapa_mental_repository,
            app_version=__version__,
        ),
        qualitative_repository=qualitative_repository,
        avaliacoes_qualitativas_migration=AvaliacoesQualitativasMigrationService(
            persistencia.manager,
            persistencia.paths,
            persistencia.backup,
            repo=qualitative_repository,
            app_version=__version__,
        ),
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
