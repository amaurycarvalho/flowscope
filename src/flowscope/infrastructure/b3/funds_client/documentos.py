"""Listagem de relatórios estruturados e download do HTML dos documentos."""

import logging
from collections.abc import Callable
from datetime import date

import requests

from flowscope.infrastructure.b3.funds_client.constants import (
    _PAGE_SIZE,
    _PREFIXO_DOCUMENTO_HTML,
    _TIMEOUT_DOCUMENTO,
    _TIPO_PROVENTOS,
    TTL_DOCUMENTO_HTML_DIAS,
    TTL_DOCUMENTOS_LISTA_DIAS,
)
from flowscope.infrastructure.download_resiliente import (
    CircuitoHosts,
    baixar_conteudo,
    validar_html,
)

logger = logging.getLogger(__name__)


class FundosDocumentosMixin:
    """Mixin com listagem paginada e download de documentos estruturados."""

    def listar_documentos(
        self: "FundosDocumentosMixin",
        id_fnet: str,
        data_inicio: date,
        data_fim: date,
        tipo: int = _TIPO_PROVENTOS,
        type_fund: str = "FII",
        tolerante: bool = True,
    ) -> list[dict]:
        """Lista os relatórios estruturados do tipo informado, paginando quando necessário."""
        documentos: list[dict] = []
        page_number = 1
        while True:
            pagina = self._listar_pagina(
                id_fnet,
                data_inicio,
                data_fim,
                tipo,
                type_fund,
                page_number,
                tolerante=tolerante,
            )
            resultados = pagina.get("results", [])
            if isinstance(resultados, list):
                documentos.extend(resultados)
            total_pages = int(pagina.get("page", {}).get("totalPages", 1) or 1)
            if page_number >= total_pages:
                break
            page_number += 1
        return documentos

    def _listar_pagina(
        self: "FundosDocumentosMixin",
        id_fnet: str,
        data_inicio: date,
        data_fim: date,
        tipo: int,
        type_fund: str,
        page_number: int,
        tolerante: bool = True,
    ) -> dict[str, object]:
        """Busca uma página da listagem de relatórios, com cache de 1 dia.

        A B3 responde intermitentemente com lista vazia mesmo havendo documentos
        no período. Um vazio na primeira página é tratado como suspeito: a chave
        é descartada e a consulta repetida uma vez, e um vazio persistente não é
        mantido em cache.
        """
        key = self._chave_cache(
            "fund_docs", id_fnet, tipo, data_inicio, data_fim, page_number
        )

        def _fetch() -> dict[str, object]:
            return self._get_json(
                "GetStructuredReports",
                {
                    "language": "pt-br",
                    "dataInicial": data_inicio.isoformat(),
                    "dataFinal": data_fim.isoformat(),
                    "pageNumber": page_number,
                    "pageSize": _PAGE_SIZE,
                    "idFNET": id_fnet,
                    "typeFund": type_fund,
                    "type": tipo,
                },
            )

        pagina = self._pagina_do_cache(key, _fetch, id_fnet, page_number, tolerante)
        if page_number == 1 and _pagina_vazia(pagina):
            self._cache.invalidate(key)
            pagina = self._pagina_do_cache(
                key, _fetch, id_fnet, page_number, tolerante
            )
            if _pagina_vazia(pagina):
                self._cache.invalidate(key)
        return pagina

    def _pagina_do_cache(
        self: "FundosDocumentosMixin",
        key: str,
        fetch_fn: Callable[[], dict[str, object]],
        id_fnet: str,
        page_number: int,
        tolerante: bool,
    ) -> dict[str, object]:
        """Obtém a página do cache, tolerando indisponibilidade conforme o chamador."""
        try:
            return self._cache.get_or_fetch(
                key,
                ttl_days=TTL_DOCUMENTOS_LISTA_DIAS,
                fetch_fn=fetch_fn,
            )
        except requests.RequestException:
            if not tolerante:
                raise
            logger.warning(
                "Falha ao listar documentos do idFNET %s (página %d)",
                id_fnet,
                page_number,
                exc_info=True,
            )
            return {"results": [], "page": {"totalPages": 1, "totalRecords": 0}}

    def buscar_html_documento(
        self: "FundosDocumentosMixin",
        id_documento: str,
        *,
        circuito: CircuitoHosts | None = None,
        cancelar: Callable[[], None] | None = None,
        sondagem: bool = False,
    ) -> str:
        """Baixa e retorna o HTML do documento de provento informado.

        O HTML é cacheado pelo identificador do documento e compartilhado entre
        proventos (``type=41``) e informe mensal (``type=40``). Em falha de rede,
        o conteúdo armazenado é servido quando existir.
        """
        chave = self._chave_cache(_PREFIXO_DOCUMENTO_HTML, id_documento)

        def _fetch() -> dict[str, object]:
            url = (
                "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento"
                f"?id={id_documento}"
            )
            logger.info("Baixando documento %s via %s", id_documento, url)
            resp = baixar_conteudo(
                url,
                sessao=self._session,
                timeout=_TIMEOUT_DOCUMENTO,
                validar=validar_html,
                transitorios_extra=frozenset({403}),
                circuito=circuito,
                cancelar=cancelar,
                sondagem=sondagem,
            )
            if resp is None:
                raise requests.RequestException(
                    f"conteúdo HTML inválido no documento {id_documento}"
                )
            resp.encoding = resp.apparent_encoding or "utf-8"
            return {"html": resp.text}

        payload = self._cache_com_fallback(
            chave, TTL_DOCUMENTO_HTML_DIAS, _fetch
        )
        return str(payload.get("html") or "")


def _pagina_vazia(pagina: dict[str, object]) -> bool:
    """Indica se a página veio sem resultados utilizáveis."""
    resultados = pagina.get("results")
    return not isinstance(resultados, list) or not resultados
