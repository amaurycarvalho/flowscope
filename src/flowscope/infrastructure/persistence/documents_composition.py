"""Composição auxiliar de aquisição e housekeeping de documentos/notícias."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from flowscope.application.deduplicacao import DeduplicacaoConteudo
from flowscope.application.documentos.catalogo import chave_documento
from flowscope.domain.documents import DocumentoArquivo
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.infrastructure.b3.documentos_aquisicao import AquisicaoDocumentos
from flowscope.infrastructure.b3.documentos_relevantes import (
    DocumentosRelevantesProvider,
)
from flowscope.infrastructure.b3.informe_mensal_cache import (
    InformeMensalArquivoProvider,
)
from flowscope.infrastructure.b3.noticias_carga import AquisicaoNoticias
from flowscope.infrastructure.b3.noticias_index import NoticiasIndexStore
from flowscope.infrastructure.b3.noticias_shards import (
    NoticiasSummaryStore,
    NoticiasTextStore,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.content_hashes import (
    JsonHashStore,
    caminho_hashes_documentos,
    caminho_hashes_noticias,
    hash_de_caminho,
    hash_sha256,
)
from flowscope.infrastructure.deduplicacao import (
    executar_housekeeping_documentos,
    executar_housekeeping_noticias,
)
from flowscope.infrastructure.document_summaries import JsonDocumentSummaryStore
from flowscope.infrastructure.document_texts import JsonDocumentTextStore
from flowscope.infrastructure.persistence.documents_gate import (
    GatedDocumentSummaryStore,
    GatedDocumentTextStore,
    GatedHashStore,
    GatedNoticiasIndexStore,
    GatedUrlStore,
    SQLiteDocumentSummaryStore,
    SQLiteDocumentTextStore,
    SQLiteHashStore,
    SQLiteNoticiasIndexStore,
    SQLiteUrlStore,
)
from flowscope.infrastructure.persistence.documents_repository import (
    ESCOPO_NOTICIAS,
    DocumentsRepository,
    escopo_documentos,
)
from flowscope.infrastructure.url_downloads import (
    url_store_documentos,
    url_store_noticias,
)


@dataclass(frozen=True)
class AquisicoesDocumentosNoticias:
    """Aquisições, stores gateados e funções de housekeeping do domínio."""

    aquisicao_documentos: AquisicaoDocumentos
    aquisicao_noticias: AquisicaoNoticias
    deduplicar_documentos: Callable[[str, object], None]
    deduplicar_noticias: Callable[[object], None]
    noticias_hash: GatedHashStore
    noticias_url: GatedUrlStore
    noticias_index: GatedNoticiasIndexStore


def resolvedor_chave_gateado(
    base: Path, gate: object, repo: DocumentsRepository
) -> Callable:
    """Resolve a chave do RG consultando o hash na fonte ativa."""

    def chave(arquivo: DocumentoArquivo) -> str:
        relativo = chave_documento(arquivo.caminho, base)
        if gate.active_source(DOMINIO_DOCUMENTOS_NOTICIAS) == "sqlite":  # type: ignore[attr-defined]
            escopo = escopo_documentos(arquivo.ticker)
            return repo.hash_de_relativo(escopo, relativo) or relativo
        return hash_de_caminho(base, arquivo.ticker, relativo) or relativo

    return chave


def montar_aquisicoes_documentos_noticias(
    base: Path,
    cache: CacheManager,
    repo: DocumentsRepository,
    gate: object,
) -> AquisicoesDocumentosNoticias:
    """Monta aquisições e housekeeping gateados do domínio."""
    noticias_hash = GatedHashStore(
        gate=gate,
        legacy=JsonHashStore(caminho_hashes_noticias(base)),
        sqlite=SQLiteHashStore(repo, ESCOPO_NOTICIAS),
    )
    noticias_url = GatedUrlStore(
        gate=gate,
        legacy=url_store_noticias(base),
        sqlite=SQLiteUrlStore(repo, ESCOPO_NOTICIAS),
    )
    noticias_index = GatedNoticiasIndexStore(
        gate=gate,
        legacy=NoticiasIndexStore(cache_dir=base),
        sqlite=SQLiteNoticiasIndexStore(repo, base),
    )

    def dedup_docs(ticker: str, token: object) -> None:
        """Executa housekeeping de documentos na fonte ativa."""
        escopo = escopo_documentos(ticker)
        hash_gate = GatedHashStore(
            gate=gate,
            legacy=JsonHashStore(caminho_hashes_documentos(base, ticker)),
            sqlite=SQLiteHashStore(repo, escopo),
        )
        url_gate = GatedUrlStore(
            gate=gate,
            legacy=url_store_documentos(base, ticker),
            sqlite=SQLiteUrlStore(repo, escopo),
        )
        summary_store = GatedDocumentSummaryStore(
            gate=gate,
            legacy=JsonDocumentSummaryStore(cache_dir=base),
            sqlite=SQLiteDocumentSummaryStore(repo),
        )
        text_store = GatedDocumentTextStore(
            gate=gate,
            legacy=JsonDocumentTextStore(cache_dir=base),
            sqlite=SQLiteDocumentTextStore(repo),
        )
        executar_housekeeping_documentos(
            base,
            ticker,
            token,  # type: ignore[arg-type]
            hash_store=hash_gate,
            summary_store=summary_store,
            text_store=text_store,
            url_store=url_gate,
        )

    def dedup_noticias(token: object) -> None:
        """Executa housekeeping de notícias na fonte ativa."""
        summary_store = GatedDocumentSummaryStore(
            gate=gate,
            legacy=NoticiasSummaryStore(cache_dir=base),
            sqlite=SQLiteDocumentSummaryStore(repo),
        )
        text_store = GatedDocumentTextStore(
            gate=gate,
            legacy=NoticiasTextStore(cache_dir=base),
            sqlite=SQLiteDocumentTextStore(repo),
        )
        executar_housekeeping_noticias(
            base,
            token,  # type: ignore[arg-type]
            hash_store=noticias_hash,
            index_store=noticias_index,
            summary_store=summary_store,
            text_store=text_store,
            url_store=noticias_url,
        )

    def dedup_doc_service(ticker: str) -> DeduplicacaoConteudo:
        """Serviço de deduplicação de documentos na fonte ativa."""
        return DeduplicacaoConteudo(
            GatedHashStore(
                gate=gate,
                legacy=JsonHashStore(caminho_hashes_documentos(base, ticker)),
                sqlite=SQLiteHashStore(repo, escopo_documentos(ticker)),
            ),
            hash_sha256,
            base,
        )

    aquisicao_documentos = AquisicaoDocumentos(
        cache=cache,
        documentos=DocumentosRelevantesProvider(
            cache=cache,
            cache_dir=base / "documentos-relevantes",
            dedup_factory=dedup_doc_service,
            url_factory=lambda ticker: GatedUrlStore(
                gate=gate,
                legacy=url_store_documentos(base, ticker),
                sqlite=SQLiteUrlStore(repo, escopo_documentos(ticker)),
            ),
        ),
        informes=InformeMensalArquivoProvider(
            cache=cache,
            cache_dir=base / "informe-mensal",
            dedup_factory=dedup_doc_service,
        ),
    )
    aquisicao_noticias = AquisicaoNoticias(
        cache=cache,
        index_store=noticias_index,
        hash_store=noticias_hash,
        url_store=noticias_url,
    )
    return AquisicoesDocumentosNoticias(
        aquisicao_documentos=aquisicao_documentos,
        aquisicao_noticias=aquisicao_noticias,
        deduplicar_documentos=dedup_docs,
        deduplicar_noticias=dedup_noticias,
        noticias_hash=noticias_hash,
        noticias_url=noticias_url,
        noticias_index=noticias_index,
    )


__all__ = [
    "AquisicoesDocumentosNoticias",
    "montar_aquisicoes_documentos_noticias",
    "resolvedor_chave_gateado",
]
