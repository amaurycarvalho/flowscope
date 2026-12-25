"""Coleta de notícias candidatas relacionadas a um ticker."""

from __future__ import annotations

import logging
import re
from functools import lru_cache

from flowscope.application.document_text_port import DocumentTextStore
from flowscope.application.mapa_mental.fontes_comum import (
    conteudo_prioritario,
    hash_fonte,
)
from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.prefiltro_lexical import (
    consultar_indice_lexical,
)
from flowscope.application.mapa_mental.progresso import (
    ProgressoCallback,
    escalonar,
    notificar,
)
from flowscope.application.noticias.catalogo import NoticiasCatalogo
from flowscope.domain.noticias import ESCOPO_NOTICIAS

logger = logging.getLogger("flowscope")


@lru_cache(maxsize=256)
def _padrao_ticker(codigo: str) -> re.Pattern[str]:
    """Compila e cacheia o padrão de menção ao token do ticker."""
    return re.compile(
        rf"(?<![A-Z0-9]){re.escape(codigo)}(?![A-Z0-9])", re.IGNORECASE
    )


def menciona_ticker(ticker: str, *textos: str | None) -> bool:
    """Indica se algum texto menciona o ticker como token isolado."""
    codigo = ticker.strip().upper()
    if not codigo:
        return False
    padrao = _padrao_ticker(codigo)
    return any(padrao.search(texto or "") for texto in textos)


class ColetorNoticiasMapa:
    """Pré-filtra notícias em cache por menção ao ticker, sem baixar conteúdo."""

    def __init__(
        self: ColetorNoticiasMapa,
        *,
        noticias_catalogo: NoticiasCatalogo | None = None,
        noticias_text_store: DocumentTextStore | None = None,
        busca_textual: object | None = None,
        max_candidatas_noticia: int = 30,
        max_caracteres: int = 8000,
    ) -> None:
        """Guarda o catálogo, o store de texto, a busca lexical e os limites."""
        self._noticias = noticias_catalogo
        self._noticias_text = noticias_text_store
        self._busca_textual = busca_textual
        self._max_candidatas = max(max_candidatas_noticia, 1)
        self._max_caracteres = max(max_caracteres, 1)

    def coletar(
        self: ColetorNoticiasMapa,
        ticker: str,
        progress: ProgressoCallback | None = None,
    ) -> list[FonteColetada]:
        """Retorna notícias candidatas que mencionam o ticker."""
        if self._noticias is None:
            return []
        self._reportar(
            progress, "Lendo catálogo de notícias do cache", 3
        )
        try:
            arquivos = self._noticias.arquivos()
        except Exception:
            logger.warning(
                "Falha ao ler catálogo de notícias", exc_info=True
            )
            return []
        self._reportar(
            progress, f"Filtrando {len(arquivos)} notícias em cache", 4
        )
        candidatas_indice = self._candidatas_lexicais(ticker)
        if candidatas_indice is not None:
            return self._coletar_candidatas_indice(
                ticker, arquivos, candidatas_indice
            )
        textos = self._textos_em_lote()
        candidatas: list[FonteColetada] = []
        vistos: set[str] = set()
        for indice, arquivo in enumerate(arquivos, start=1):
            if len(candidatas) >= self._max_candidatas:
                break
            if indice % 100 == 0:
                self._reportar(
                    progress,
                    f"Filtrando notícias ({indice}/{len(arquivos)})",
                    escalonar(indice, len(arquivos), 4, 5),
                )
            fonte = self._fonte(ticker, arquivo, textos)
            if fonte is None or fonte.hash in vistos:
                continue
            vistos.add(fonte.hash)
            candidatas.append(fonte)
        return candidatas

    def _candidatas_lexicais(self: ColetorNoticiasMapa, ticker: str) -> set[str] | None:
        """Consulta o pré-filtro lexical; ``None`` indica fallback legado."""
        return consultar_indice_lexical(
            self._busca_textual, ticker, self._max_candidatas
        )

    def _coletar_candidatas_indice(
        self: ColetorNoticiasMapa,
        ticker: str,
        arquivos: list,
        chaves_indice: set[str],
    ) -> list[FonteColetada]:
        """Valida e materializa candidatas do índice na ordem do catálogo."""
        candidatas: list[FonteColetada] = []
        vistos: set[str] = set()
        for arquivo in arquivos:
            if len(candidatas) >= self._max_candidatas:
                break
            try:
                chave = self._noticias.chave(arquivo)  # type: ignore[union-attr]
            except Exception:
                logger.warning("Falha ao resolver chave de notícia", exc_info=True)
                continue
            if _chave_curta_noticia(chave) not in chaves_indice:
                continue
            fonte = self._fonte(ticker, arquivo, None)
            if fonte is None or fonte.hash in vistos:
                continue
            vistos.add(fonte.hash)
            candidatas.append(fonte)
        return candidatas

    def _fonte(
        self: ColetorNoticiasMapa,
        ticker: str,
        arquivo: object,
        textos: dict[str, str] | None = None,
    ) -> FonteColetada | None:
        """Retorna a fonte da notícia quando há menção ao ticker."""
        try:
            chave = self._noticias.chave(arquivo)
        except Exception:
            logger.warning("Falha ao resolver chave de notícia", exc_info=True)
            return None
        texto = (
            textos.get(chave, "") if textos is not None else self._texto(chave)
        )
        nome = getattr(arquivo, "nome", "")
        curto = getattr(arquivo, "short_summary", None)
        longo = getattr(arquivo, "long_summary", None)
        if not menciona_ticker(ticker, nome, curto, longo, texto):
            return None
        partes = (longo, curto, texto)
        conteudo = conteudo_prioritario(
            partes, self._max_caracteres, prefixo=nome
        )
        if not conteudo:
            return None
        return FonteColetada(
            chave=chave,
            tipo="noticia",
            titulo=nome,
            caminho=getattr(arquivo, "url", None)
            or str(getattr(arquivo, "caminho", "")),
            data=getattr(arquivo, "data_publicacao", "")
            or f"{getattr(arquivo, 'ano', 0):04d}-{getattr(arquivo, 'mes', 0):02d}",
            hash=hash_fonte(partes),
            conteudo=conteudo,
        )

    @staticmethod
    def _reportar(
        progress: ProgressoCallback | None, mensagem: str, atual: int
    ) -> None:
        """Publica progresso tolerando ausência do callback."""
        notificar(progress, mensagem, atual, 100)

    def _textos_em_lote(self: ColetorNoticiasMapa) -> dict[str, str] | None:
        """Lê os textos das notícias de uma vez quando o store suporta."""
        store = self._store_textos()
        textos = getattr(store, "textos", None) if store is not None else None
        if not callable(textos):
            return None
        try:
            resultado = textos(ESCOPO_NOTICIAS)
        except Exception:
            logger.warning("Falha ao ler textos de notícias", exc_info=True)
            return None
        return resultado if isinstance(resultado, dict) else None

    def _store_textos(self: ColetorNoticiasMapa) -> object | None:
        """Retorna o store de textos de notícias, com fallback no catálogo."""
        store = self._noticias_text
        if store is None and self._noticias is not None:
            store = getattr(self._noticias, "text_store", None)
        return store

    def _texto(self: ColetorNoticiasMapa, chave: str) -> str:
        """Retorna o texto em cache da notícia, tolerando ausência do store."""
        store = self._store_textos()
        if store is None:
            return ""
        try:
            return store.obter(ESCOPO_NOTICIAS, chave) or ""
        except Exception:
            logger.warning(
                "Falha ao ler texto da notícia %s", chave, exc_info=True
            )
            return ""


def _chave_curta_noticia(chave: str) -> str:
    """Deriva a chave curta da notícia usada nos caminhos da árvore."""
    from flowscope.application.noticias.fonte_chat import chave_curta

    return chave_curta(chave)
