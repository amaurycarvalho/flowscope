"""Coleta cache-only de documentos e notícias para o mapa mental."""

from __future__ import annotations

import logging
from pathlib import Path

from flowscope.application.document_text_port import DocumentTextStore
from flowscope.application.documentos.catalogo import (
    ConsultarCatalogoUseCase,
    chave_documento,
)
from flowscope.application.mapa_mental.fontes_comum import (
    conteudo_prioritario,
    hash_fonte,
)
from flowscope.application.mapa_mental.fontes_noticias import (
    ColetorNoticiasMapa,
    menciona_ticker,
)
from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.progresso import (
    ProgressoCallback,
    notificar,
)
from flowscope.application.noticias.catalogo import NoticiasCatalogo
from flowscope.domain.documents import DocumentoArquivo

logger = logging.getLogger("flowscope")

MAX_FONTES_PADRAO = 40
MAX_CANDIDATAS_NOTICIA_PADRAO = 30
MAX_CARACTERES_FONTE_PADRAO = 8000

__all__ = [
    "MAX_CANDIDATAS_NOTICIA_PADRAO",
    "MAX_CARACTERES_FONTE_PADRAO",
    "MAX_FONTES_PADRAO",
    "ColetorFontesMapa",
    "_menciona_ticker",
]

_menciona_ticker = menciona_ticker


def _arquivos_do_catalogo(catalogo: object) -> list[DocumentoArquivo]:
    """Retorna os arquivos da hierarquia ``CatalogoTicker`` em ordem."""
    arquivos: list[DocumentoArquivo] = []
    for ano in getattr(catalogo, "anos", ()):
        for mes in getattr(ano, "meses", ()):
            for categoria in getattr(mes, "categorias", ()):
                arquivos.extend(categoria.arquivos)
    return arquivos


class ColetorFontesMapa:
    """Lê documentos e notícias em cache, sem baixar, extrair ou resumir."""

    def __init__(
        self: ColetorFontesMapa,
        *,
        consultar_catalogo: ConsultarCatalogoUseCase | None = None,
        base_dir: Path | None = None,
        text_store: DocumentTextStore | None = None,
        noticias_catalogo: NoticiasCatalogo | None = None,
        noticias_text_store: DocumentTextStore | None = None,
        busca_textual: object | None = None,
        max_fontes: int = MAX_FONTES_PADRAO,
        max_candidatas_noticia: int = MAX_CANDIDATAS_NOTICIA_PADRAO,
        max_caracteres: int = MAX_CARACTERES_FONTE_PADRAO,
    ) -> None:
        """Guarda as fontes de leitura e os tetos de coleta."""
        self._consultar = consultar_catalogo
        self._base = base_dir
        self._text_store = text_store
        self._max_fontes = max(max_fontes, 1)
        self._max_caracteres = max(max_caracteres, 1)
        self._noticias = ColetorNoticiasMapa(
            noticias_catalogo=noticias_catalogo,
            noticias_text_store=noticias_text_store,
            busca_textual=busca_textual,
            max_candidatas_noticia=max_candidatas_noticia,
            max_caracteres=max_caracteres,
        )

    def coletar_documentos(
        self: ColetorFontesMapa,
        ticker: str,
        progress: ProgressoCallback | None = None,
    ) -> list[FonteColetada]:
        """Retorna documentos do ticker com resumo ou texto em cache."""
        codigo = ticker.strip().upper()
        if self._consultar is None:
            return []
        self._reportar(
            progress, "Lendo catálogo de documentos do cache", 1
        )
        try:
            catalogo = self._consultar.executar(codigo)
        except Exception:
            logger.warning(
                "Falha ao ler catálogo de documentos de %s",
                codigo,
                exc_info=True,
            )
            return []
        textos = self._textos_em_lote(codigo)
        fontes: list[FonteColetada] = []
        vistos: set[str] = set()
        for arquivo in _arquivos_do_catalogo(catalogo):
            fonte = self._fonte_documento(codigo, arquivo, textos)
            if fonte is None or fonte.chave in vistos:
                continue
            vistos.add(fonte.chave)
            fontes.append(fonte)
            if len(fontes) >= self._max_fontes:
                break
        self._reportar(
            progress, f"Documentos elegíveis em cache: {len(fontes)}", 3
        )
        return fontes

    @staticmethod
    def _reportar(
        progress: ProgressoCallback | None, mensagem: str, atual: int
    ) -> None:
        """Publica progresso tolerando ausência do callback."""
        notificar(progress, mensagem, atual, 100)

    def _textos_em_lote(
        self: ColetorFontesMapa, ticker: str
    ) -> dict[str, str] | None:
        """Lê os textos do ticker de uma vez quando o store suporta."""
        store = self._text_store
        textos = getattr(store, "textos", None) if store is not None else None
        if not callable(textos):
            return None
        try:
            resultado = textos(ticker)
        except Exception:
            logger.warning(
                "Falha ao ler textos de documentos de %s", ticker, exc_info=True
            )
            return None
        return resultado if isinstance(resultado, dict) else None

    def _fonte_documento(
        self: ColetorFontesMapa,
        ticker: str,
        arquivo: DocumentoArquivo,
        textos: dict[str, str] | None = None,
    ) -> FonteColetada | None:
        """Retorna a fonte do documento a partir do cache disponível."""
        base = self._base if self._base is not None else arquivo.caminho.parent
        chave = chave_documento(arquivo.caminho, base)
        texto = ""
        if textos is not None:
            texto = textos.get(chave, "")
        elif self._text_store is not None:
            try:
                texto = self._text_store.obter(ticker, chave) or ""
            except Exception:
                logger.warning(
                    "Falha ao ler texto de %s/%s", ticker, chave, exc_info=True
                )
        partes = (arquivo.long_summary, arquivo.short_summary, texto)
        conteudo = conteudo_prioritario(partes, self._max_caracteres)
        if not conteudo:
            return None
        return FonteColetada(
            chave=chave,
            tipo="documento",
            titulo=arquivo.nome,
            caminho=str(arquivo.caminho),
            data=f"{arquivo.ano:04d}-{arquivo.mes:02d}",
            hash=hash_fonte(partes),
            conteudo=conteudo,
        )

    def coletar_noticias_candidatas(
        self: ColetorFontesMapa,
        ticker: str,
        progress: ProgressoCallback | None = None,
    ) -> list[FonteColetada]:
        """Retorna notícias em cache que mencionam o ticker."""
        return self._noticias.coletar(ticker, progress=progress)
