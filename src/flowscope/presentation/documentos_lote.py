"""Fachada headless e detecção de pendências do lote de documentos.

Reúne a detecção dos documentos pendentes de um ticker e a fachada sem Tk
consumida pelo lote de resumos, compartilhada entre a CLI e a GUI.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from flowscope.application.document_preview import (
    ExtracaoTexto,
    tem_texto,
)
from flowscope.application.documentos.preparacao import PreparacaoTexto
from flowscope.application.extracao_orcada import extrair_arquivo_com_orcamento
from flowscope.domain.documents import DocumentoArquivo
from flowscope.domain.noticias import SECAO_GERAL

logger = logging.getLogger("flowscope")


@dataclass(frozen=True)
class PendenciasDocumentos:
    """Documentos pendentes de um ticker e estado da inferência pendente."""

    documentos: tuple[DocumentoArquivo, ...] = ()
    inferencia_pendente: bool = False

    @property
    def vazia(self: PendenciasDocumentos) -> bool:
        """Indica se não há qualquer pendência de resumo ou inferência."""
        return not self.documentos and not self.inferencia_pendente


def arquivos_do_ticker(
    catalogo_use_case: object, ticker: str
) -> list[DocumentoArquivo]:
    """Achata o catálogo do ticker na lista de arquivos."""
    catalogo = catalogo_use_case.executar(ticker)
    return [
        arquivo
        for ano in catalogo.anos
        for mes in ano.meses
        for categoria in mes.categorias
        for arquivo in categoria.arquivos
    ]


def textos_do_ticker(text_store: object, ticker: str) -> dict:
    """Lê os textos persistidos do ticker, quando o store em massa suportar."""
    bulk = getattr(text_store, "textos", None)
    if not callable(bulk):
        return {}
    try:
        return bulk(ticker) or {}
    except Exception:
        return {}


def _sem_texto(
    textos: dict,
    summary_service: object,
    arquivo: DocumentoArquivo,
) -> bool:
    """Indica se o texto do documento é marcador de ausência ou branco."""
    chave = summary_service.chave(arquivo)
    texto = textos.get(chave)
    return texto is not None and not tem_texto(texto)


def _rgs_pendentes(
    guidance_service: object | None,
    ticker: str,
    arquivos: list[DocumentoArquivo],
) -> list[DocumentoArquivo]:
    """Resolve os RGs já resumidos pendentes de avaliação de guidance."""
    if guidance_service is None:
        return []
    com_resumo = [a for a in arquivos if a.long_summary is not None]
    try:
        pendentes, _ = guidance_service.estado_arvore(ticker, com_resumo)
    except Exception:
        return []
    caminhos = {a.caminho for a in pendentes}
    return [a for a in arquivos if a.caminho in caminhos]


def _inferencia_pendente(inferencia: object | None, ticker: str) -> bool:
    """Indica se o ticker possui inferência elegível ainda pendente."""
    metodo = getattr(inferencia, "precisa_inferencia", None)
    if not callable(metodo):
        return False
    try:
        return bool(metodo(ticker))
    except Exception:
        return False


def detectar_pendencias_documentos(
    *,
    catalogo_use_case: object,
    summary_service: object,
    text_store: object,
    ticker: str,
    guidance_service: object | None = None,
    inferencia: object | None = None,
) -> PendenciasDocumentos:
    """Resolve os documentos pendentes e a inferência pendente de um ticker.

    Mantém os critérios compartilhados do lote: resumo ausente ou truncado,
    Relatório Gerencial com guidance acionável, exclusão de ausência definitiva
    de texto e verificação opcional de inferência pendente.
    """
    arquivos = arquivos_do_ticker(catalogo_use_case, ticker)
    textos = textos_do_ticker(text_store, ticker)
    pendentes = [
        arquivo
        for arquivo in arquivos
        if summary_service.precisa_resumo_ausente(
            arquivo, sem_texto=_sem_texto(textos, summary_service, arquivo)
        )
    ]
    pendentes.extend(_rgs_pendentes(guidance_service, ticker, arquivos))
    return PendenciasDocumentos(
        documentos=tuple(pendentes),
        inferencia_pendente=_inferencia_pendente(inferencia, ticker),
    )


class PainelDocumentosHeadless:
    """Fachada headless mínima para o lote de resumos."""

    def __init__(
        self: PainelDocumentosHeadless,
        summary: object,
        text_store: object,
        guidance: object | None = None,
        seletor: str | None = None,
        baixar_vinculo: Callable | None = None,
        resolver_vinculo: bool = False,
    ) -> None:
        """Guarda os serviços de resumo, texto, guidance e extração."""
        self._summary = summary
        self._text_store = text_store
        self._guidance = guidance
        self._seletor = seletor
        self._baixar_vinculo = baixar_vinculo
        self._resolver_vinculo = resolver_vinculo

    def chave(self: PainelDocumentosHeadless, arquivo: DocumentoArquivo) -> str:
        """Chave de texto/resumo do documento."""
        return self._summary.chave(arquivo)

    def texto_cacheado(
        self: PainelDocumentosHeadless, arquivo: DocumentoArquivo
    ) -> str | None:
        """Texto persistido do documento, se houver."""
        return self._text_store.obter(arquivo.ticker, self.chave(arquivo))

    def preparar_texto(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        senha: str | None = None,
    ) -> ExtracaoTexto:
        """Extrai e persiste o texto do documento (resultado definitivo)."""
        return PreparacaoTexto(
            ler_cache=self.texto_cacheado,
            extrair=self._extrair,
            chave=self.chave,
            salvar=self._text_store.salvar,
        ).preparar(arquivo, senha)

    def _extrair(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        senha: str | None,
    ) -> ExtracaoTexto:
        """Extrai o texto e, quando aplicável, resolve o documento vinculado."""
        resultado = extrair_arquivo_com_orcamento(
            arquivo.caminho, self._seletor, senha=senha
        )
        if self._resolver_vinculo:
            return self._resolver(arquivo, resultado, senha)
        return resultado

    def _resolver(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        resultado: ExtracaoTexto,
        senha: str | None,
    ) -> ExtracaoTexto:
        """Resolve o documento vinculado da notícia "Geral" (CVM RAD/FNET)."""
        if getattr(arquivo, "secao", "") != SECAO_GERAL or self._baixar_vinculo is None:
            return resultado
        try:
            vinculo = self._baixar_vinculo(resultado.texto, senha)
        except Exception:
            logger.warning(
                "Falha ao resolver o vínculo de %s", arquivo.caminho, exc_info=True
            )
            return resultado
        if vinculo is None or not tem_texto(vinculo.texto):
            return resultado
        return vinculo

    def persistir_no_lote(self: PainelDocumentosHeadless) -> bool:
        """Grava cada resumo na thread de trabalho."""
        return True

    def gerar_e_persistir(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> object:
        """Gera o resumo e o persiste."""
        return self._summary.gerar_e_persistir(arquivo, texto)

    def gerar_resumo_estrito(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> object:
        """Gera o resumo propagando falhas, sem gravar."""
        return self._summary.gerar_estrito(arquivo, texto)

    def avaliar_guidance(
        self: PainelDocumentosHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
        resumo: object = None,
    ) -> object:
        """Avalia o guidance do documento, quando há serviço."""
        if self._guidance is None:
            return None
        return self._guidance.avaliar(arquivo, texto, resumo)
