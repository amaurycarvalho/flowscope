"""Adaptadores de composição das fatias de Documentos, Notícias, Mapa Mental e Renda Fixa."""

from __future__ import annotations

from collections.abc import Callable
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
from flowscope.application.mapa_mental.atualizar import AtualizarMapaMentalUseCase
from flowscope.application.mapa_mental.fontes import ColetorFontesMapa
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.application.noticias.catalogo import ConsultarCatalogoNoticiasUseCase
from flowscope.application.renda_fixa import (
    AquisicaoTitulos,
    ConsultarTitulosUseCase,
    InferirDireitosObrigacoesUseCase,
)
from flowscope.domain.documents import DocumentoArquivo
from flowscope.domain.llm import LLMPort
from flowscope.infrastructure.b3.fund_identity_store import JsonFundIdentityStore
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import B3FundosClient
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
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.content_hashes import hash_de_caminho
from flowscope.infrastructure.cvm.acionistas import CvmAcionistasSource
from flowscope.infrastructure.cvm.identity import resolver_identidade
from flowscope.infrastructure.cvm.renda_fixa_cache import RepositorioTitulosJson
from flowscope.infrastructure.cvm.renda_fixa_inferencias_cache import (
    RepositorioInferenciasJson,
)
from flowscope.infrastructure.cvm.renda_fixa_source import CvmTitulosSource
from flowscope.infrastructure.document_catalog import DocumentCatalog
from flowscope.infrastructure.document_summaries import JsonDocumentSummaryStore
from flowscope.infrastructure.document_texts import JsonDocumentTextStore
from flowscope.infrastructure.feature_flags import feature_flag
from flowscope.infrastructure.fii.guidance_extraction import extrair_guidance
from flowscope.infrastructure.guidance_store import JsonGuidanceStore
from flowscope.infrastructure.llm.config import llm_configurada, load_llm_config
from flowscope.infrastructure.llm.config_adapter import InfrastructureLLMConfig
from flowscope.infrastructure.llm.factory import create_llm_provider
from flowscope.infrastructure.mind_map_store import JsonMindMapStore
from flowscope.infrastructure.persistence.documents_composition import (
    resolvedor_chave_gateado,
)
from flowscope.infrastructure.persistence.documents_gate import (
    GatedDocumentSummaryStore,
    GatedDocumentTextStore,
    GatedGuidanceStore,
    GatedNoticiasIndexStore,
    SQLiteDocumentSummaryStore,
    SQLiteDocumentTextStore,
    SQLiteGuidanceStore,
    SQLiteNoticiasIndexStore,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)
from flowscope.infrastructure.persistence.mapa_mental_gate import (
    GatedMindMapStore,
    SQLiteMindMapStore,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)

__all__ = [
    "AdaptadoresDocumentos",
    "AdaptadoresMapaMental",
    "AdaptadoresNoticias",
    "AdaptadoresRendaFixa",
    "montar_adaptadores_documentos",
    "montar_adaptadores_mapa_mental",
    "montar_adaptadores_noticias",
    "montar_adaptadores_renda_fixa",
    "resolvedor_chave_documento",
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
