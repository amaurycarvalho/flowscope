"""Fachada headless e detecção de pendências do lote de notícias.

Permite ao worker de "Atualizar tudo" detectar notícias pendentes a partir do
cache e resumi-las sem tocar em widgets Tk, reutilizando as mesmas regras de
pendência, ordenação e persistência do painel de Notícias.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from flowscope.application.document_preview import (
    SELETOR_CONTEUDO_DETALHE,
    ExtracaoTexto,
    StatusExtracao,
    tem_texto,
    texto_preview,
)
from flowscope.application.documentos.document_summary import (
    DocumentSummaryService,
)
from flowscope.application.documentos.preparacao import PreparacaoTexto
from flowscope.application.extracao_orcada import extrair_arquivo_com_orcamento
from flowscope.application.noticias.catalogo import arquivos_das_secoes
from flowscope.application.noticias.lote import pendentes_ordenados
from flowscope.domain.documents import DocumentoArquivo
from flowscope.domain.noticias import SECAO_GERAL, apontador_pendente
from flowscope.presentation.documentos_lote import textos_do_ticker

logger = logging.getLogger("flowscope")


@dataclass(frozen=True)
class RecursosNoticiasWatchlist:
    """Serviços necessários às etapas de notícias e resumo de notícias do lote."""

    disponivel: Callable[[], bool]
    painel: object
    detectar_pendencias: Callable[[], list] | None = None


class PainelNoticiasHeadless:
    """Fachada sem Tk do painel de Notícias para o lote de resumo."""

    def __init__(
        self: PainelNoticiasHeadless,
        catalogo_use_case: object,
        summary: DocumentSummaryService,
        text_store: object,
        baixar_vinculo: Callable[..., ExtracaoTexto | None] | None = None,
    ) -> None:
        """Guarda os serviços de catálogo, resumo, texto e vínculo."""
        self._catalogo_uc = catalogo_use_case
        self._summary = summary
        self._text_store = text_store
        self._baixar_vinculo = baixar_vinculo

    def chave(self: PainelNoticiasHeadless, arquivo: DocumentoArquivo) -> str:
        """Chave de texto/resumo da notícia."""
        return self._summary.chave(arquivo)

    def _apontador_pendente(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> bool:
        """Indica se o texto é o apontador de notícia "Geral" não resolvido."""
        if getattr(arquivo, "secao", "") != SECAO_GERAL:
            return False
        corpo = texto_preview(arquivo.caminho, SELETOR_CONTEUDO_DETALHE)
        return apontador_pendente(texto, corpo)

    def texto_cacheado(
        self: PainelNoticiasHeadless, arquivo: DocumentoArquivo
    ) -> str | None:
        """Texto persistido, invalidando apontadores ainda não resolvidos."""
        texto = self._text_store.obter(arquivo.ticker, self.chave(arquivo))
        if texto is None:
            return None
        if self._apontador_pendente(arquivo, texto):
            return None
        return texto

    def _extrair(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        senha: str | None,
    ) -> ExtracaoTexto:
        """Extrai o corpo da notícia e, quando aplicável, resolve o vínculo."""
        resultado = extrair_arquivo_com_orcamento(
            arquivo.caminho, SELETOR_CONTEUDO_DETALHE
        )
        if getattr(arquivo, "secao", "") != SECAO_GERAL:
            return resultado
        return self._resolver_vinculo(resultado, senha)

    def _resolver_vinculo(
        self: PainelNoticiasHeadless,
        resultado: ExtracaoTexto,
        senha: str | None,
    ) -> ExtracaoTexto:
        """Resolve o documento vinculado da notícia "Geral" (CVM RAD/FNET)."""
        if self._baixar_vinculo is None:
            return resultado
        try:
            vinculo = self._baixar_vinculo(resultado.texto, senha)
        except Exception:
            logger.warning(
                "Falha ao resolver o documento vinculado da notícia",
                exc_info=True,
            )
            return resultado
        if vinculo is not None and vinculo.status is StatusExtracao.PROTEGIDO:
            return ExtracaoTexto(resultado.texto, StatusExtracao.PROTEGIDO)
        if vinculo is None or not tem_texto(vinculo.texto):
            return resultado
        return vinculo

    def preparar_texto(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        senha: str | None = None,
    ) -> ExtracaoTexto:
        """Extrai e persiste o texto da notícia (resultado definitivo)."""
        return PreparacaoTexto(
            ler_cache=self.texto_cacheado,
            extrair=self._extrair,
            chave=self.chave,
            salvar=self._text_store.salvar,
        ).preparar(arquivo, senha)

    def texto_utilizavel(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> bool:
        """Indica se o texto serve para resumir (não é apontador pendente)."""
        return tem_texto(texto) and not self._apontador_pendente(
            arquivo, texto
        )

    def persistir_no_lote(self: PainelNoticiasHeadless) -> bool:
        """Grava cada resumo na thread de trabalho."""
        return True

    def gerar_e_persistir(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> object:
        """Gera o resumo e o persiste."""
        return self._summary.gerar_e_persistir(arquivo, texto)

    def gerar_resumo_estrito(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
    ) -> object:
        """Gera o resumo propagando falhas, sem gravar."""
        return self._summary.gerar_estrito(arquivo, texto)

    def avaliar_guidance(
        self: PainelNoticiasHeadless,
        arquivo: DocumentoArquivo,
        texto: str,
        resumo: object = None,
    ) -> object:
        """Notícias não possuem avaliação de guidance."""
        return None

    def _arquivos(self: PainelNoticiasHeadless) -> list[DocumentoArquivo]:
        """Lê as notícias em cache a partir do catálogo."""
        catalogo = self._catalogo_uc.secoes()
        return list(arquivos_das_secoes(catalogo))

    def _sem_texto(
        self: PainelNoticiasHeadless,
        arquivos: list[DocumentoArquivo],
    ) -> frozenset:
        """Resolve os caminhos com ausência definitiva de texto no cache."""
        if not arquivos:
            return frozenset()
        textos = textos_do_ticker(self._text_store, arquivos[0].ticker)
        if not textos:
            return frozenset()
        caminhos = set()
        for arquivo in arquivos:
            texto = textos.get(self.chave(arquivo))
            if texto is not None and not tem_texto(texto):
                caminhos.add(arquivo.caminho)
        return frozenset(caminhos)

    def pendentes_ordenados(
        self: PainelNoticiasHeadless,
    ) -> list[DocumentoArquivo]:
        """Retorna as notícias pendentes na ordem de application/noticias/lote.py."""
        arquivos = self._arquivos()
        sem_texto = self._sem_texto(arquivos)
        return pendentes_ordenados(
            arquivos,
            precisa=lambda arquivo: self._summary.precisa_resumo_ausente(
                arquivo, sem_texto=arquivo.caminho in sem_texto
            ),
        )
