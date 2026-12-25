"""Verificação de candidatos de notícias por ticker na equivalência."""
from __future__ import annotations

import re

from flowscope.application.mapa_mental.fontes_noticias import menciona_ticker
from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.documents_importers import (
    _carregar_indice_noticias,
    _carregar_resumos,
    _carregar_textos,
)
from flowscope.infrastructure.persistence.documents_repository import (
    ESCOPO_NOTICIAS,
    DocumentsRepository,
)


class DocumentsEquivalenceCandidatesMixin:
    """Compara candidatos de notícias por ticker via FTS e legado."""

    def _check_candidatos_noticias(
        self: DocumentsRepository
    ) -> EquivalenceCheck:
        """Compara candidatos de notícias por ticker via FTS com o legado."""
        index_file = self._root / "noticias" / "index.json"
        if not index_file.is_file():
            return self._check("noticias_candidatos_ticker", True, "sem notícias")
        registros = _carregar_indice_noticias(self._root, index_file)
        metas = {
            str(registro.payload["relativo"]): registro.payload
            for registro in registros
            if registro.is_valid
            and registro.payload.get("tipo_registro") == "noticia"
        }
        resumos = self._resumos_noticias_legados()
        textos = self._textos_noticias_legados()
        tickers = self._tickers_do_corpus()
        por_ticker = self._todos_candidatos_legados(
            tickers, metas, resumos, textos
        )
        for ticker in tickers:
            legados = por_ticker[ticker]
            indices = self._candidatos_indice(ticker)
            if legados != indices:
                return self._check(
                    "noticias_candidatos_ticker",
                    False,
                    f"ticker={ticker} legado={sorted(legados)[:5]} "
                    f"indice={sorted(indices)[:5]}",
                )
        return self._check("noticias_candidatos_ticker", True)

    def _todos_candidatos_legados(
        self: DocumentsRepository,
        tickers: list[str],
        metas: dict[str, dict],
        resumos: dict[str, tuple[str, str]],
        textos: dict[str, str],
    ) -> dict[str, set[str]]:
        """Varre as notícias uma vez, indexando menções por ticker."""
        por_ticker: dict[str, set[str]] = {
            ticker: set() for ticker in tickers
        }
        alnum = {ticker for ticker in tickers if ticker.isalnum()}
        nao_alnum = [ticker for ticker in tickers if not ticker.isalnum()]
        for relativo, meta in metas.items():
            partes = _partes_noticia(meta, resumos.get(relativo), textos.get(relativo))
            _adicionar_mencoes_alnum(partes, alnum, por_ticker, relativo)
            _adicionar_mencoes_nao_alnum(partes, nao_alnum, por_ticker, relativo)
        return por_ticker

    def _candidatos_legados(
        self: DocumentsRepository,
        ticker: str,
        metas: dict[str, dict],
        resumos: dict[str, tuple[str, str]],
        textos: dict[str, str],
    ) -> set[str]:
        """Lista as notícias que mencionam o ticker na varredura legada."""
        candidatos: set[str] = set()
        for relativo, meta in metas.items():
            curto, longo = resumos.get(relativo, ("", ""))
            if menciona_ticker(
                ticker,
                str(meta.get("titulo") or ""),
                curto,
                longo,
                textos.get(relativo, ""),
            ):
                candidatos.add(relativo)
        return candidatos

    def _candidatos_indice(
        self: DocumentsRepository, ticker: str
    ) -> set[str]:
        """Lista as notícias candidatas pelo índice FTS com validação exata."""
        linhas = self._repo.buscar_lexical(
            consulta=ticker, filtro={"escopo": ESCOPO_NOTICIAS}
        )
        return {
            str(linha["chave_estavel"])
            for linha in linhas
            if menciona_ticker(
                ticker,
                str(linha.get("titulo") or ""),
                str(linha.get("resumo") or ""),
                str(linha.get("texto") or ""),
            )
        }

    def _textos_noticias_legados(
        self: DocumentsRepository
    ) -> dict[str, str]:
        """Lê textos legados das notícias (shards e NOTICIAS.json)."""
        pasta = self._root / "document-texts"
        arquivos = (
            sorted(pasta.glob("NOTICIAS*.json")) if pasta.is_dir() else []
        )
        mapa: dict[str, str] = {}
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_textos(self._root, p)
        ):
            if registro.is_valid and registro.payload.get("ticker") == "NOTICIAS":
                mapa[str(registro.payload["chave"])] = str(
                    registro.payload["texto"]
                )
        return mapa

    def _resumos_noticias_legados(
        self: DocumentsRepository
    ) -> dict[str, tuple[str, str]]:
        """Lê resumos legados das notícias."""
        pasta = self._root / "document-summaries"
        arquivos = (
            sorted(pasta.glob("NOTICIAS*.json")) if pasta.is_dir() else []
        )
        mapa: dict[str, tuple[str, str]] = {}
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_resumos(self._root, p)
        ):
            if registro.is_valid:
                mapa[str(registro.payload["chave"])] = (
                    str(registro.payload.get("short_summary", "")),
                    str(registro.payload.get("long_summary", "")),
                )
        return mapa

    def _tickers_do_corpus(self: DocumentsRepository) -> list[str]:
        """Lista tickers representativos do acervo para equivalência."""
        tickers: set[str] = {
            str(item["ticker"])
            for item in self._repo.listar_documentos()
            if item.get("ticker")
        }
        for pasta_nome in (
            "document-summaries",
            "document-texts",
            "guidance",
            "document-hashes",
            "url-downloads",
        ):
            pasta = self._root / pasta_nome
            if not pasta.is_dir():
                continue
            for arquivo in pasta.glob("*.json"):
                if arquivo.stem.upper().startswith("NOTICIAS"):
                    continue
                tickers.add(arquivo.stem.upper())
        return sorted(tickers)


def _partes_noticia(
    meta: dict,
    resumo: tuple[str, str] | None,
    texto: str | None,
) -> tuple[str, str, str, str]:
    """Reúne título, resumos e texto usados na detecção de menções."""
    curto, longo = resumo or ("", "")
    return (
        str(meta.get("titulo") or ""),
        curto,
        longo,
        texto or "",
    )


def _adicionar_mencoes_alnum(
    partes: tuple[str, str, str, str],
    alnum: set[str],
    por_ticker: dict[str, set[str]],
    relativo: str,
) -> None:
    """Indexa menções de tickers alfanuméricos por tokenização única."""
    if not alnum:
        return
    tokens = {
        token.upper()
        for token in re.findall(r"[A-Za-z0-9]+", "\n".join(partes))
    }
    for ticker in tokens & alnum:
        por_ticker[ticker].add(relativo)


def _adicionar_mencoes_nao_alnum(
    partes: tuple[str, str, str, str],
    nao_alnum: list[str],
    por_ticker: dict[str, set[str]],
    relativo: str,
) -> None:
    """Indexa menções de tickers com caracteres não alfanuméricos."""
    for ticker in nao_alnum:
        if menciona_ticker(ticker, *partes):
            por_ticker[ticker].add(relativo)
