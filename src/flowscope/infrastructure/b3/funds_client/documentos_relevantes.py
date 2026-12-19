"""Listagem de documentos relevantes (PDF) e download dos arquivos."""

import logging
from collections.abc import Callable
from datetime import date

import requests

from flowscope.domain.structured import CATEGORIAS_RELEVANTES
from flowscope.infrastructure.b3.funds_client.constants import (
    _PAGE_SIZE,
    _TIMEOUT_DOCUMENTO,
    _URL_DOCUMENTO_PDF,
    TTL_DOCUMENTOS_RELEVANTES_DIAS,
)
from flowscope.infrastructure.download_resiliente import (
    CircuitoHosts,
    baixar_conteudo,
    validar_pdf,
)

logger = logging.getLogger(__name__)


class FundosDocumentosRelevantesMixin:
    """Mixin com listagem paginada e download de documentos relevantes."""

    def listar_documentos_relevantes(
        self: "FundosDocumentosRelevantesMixin",
        id_fnet: str | None,
        data_inicio: date,
        data_fim: date,
        category: int | str,
    ) -> list[dict]:
        """Lista os documentos relevantes de uma categoria, paginando tudo.

        Retorna lista vazia quando o ticker não foi resolvido (``id_fnet``
        nulo). O resultado bruto é cacheado por 1 dia por categoria e período.
        """
        if not id_fnet:
            return []
        codigo = int(category)
        key = (
            f"fund_docs_relevantes_{id_fnet}_{codigo}_"
            f"{data_inicio.isoformat()}_{data_fim.isoformat()}"
        )

        def _fetch() -> dict[str, object]:
            itens = self._coletar_paginas_relevantes(
                id_fnet, data_inicio, data_fim, codigo
            )
            return {"results": itens}

        payload = self._cache_com_fallback(
            key, TTL_DOCUMENTOS_RELEVANTES_DIAS, _fetch
        )
        resultados = payload.get("results") or []
        documentos = [item for item in resultados if isinstance(item, dict)]
        for documento in documentos:
            documento.setdefault("category", str(codigo))
        return documentos

    def listar_todos_documentos_relevantes(
        self: "FundosDocumentosRelevantesMixin",
        id_fnet: str | None,
        data_inicio: date,
        data_fim: date,
    ) -> list[dict]:
        """Lista as 4 categorias, tolerando falha isolada por categoria."""
        documentos: list[dict] = []
        for codigo in CATEGORIAS_RELEVANTES:
            try:
                documentos.extend(
                    self.listar_documentos_relevantes(
                        id_fnet, data_inicio, data_fim, codigo
                    )
                )
            except requests.RequestException:
                logger.warning(
                    "Falha ao listar documentos relevantes da categoria %s",
                    codigo,
                    exc_info=True,
                )
        return documentos

    def baixar_pdf_documento(
        self: "FundosDocumentosRelevantesMixin",
        id_documento: str,
        *,
        circuito: CircuitoHosts | None = None,
        cancelar: Callable[[], None] | None = None,
        sondagem: bool = False,
    ) -> bytes | None:
        """Baixa o PDF do documento pelo download resiliente compartilhado.

        Valida a assinatura ``%PDF`` (repetindo conteúdo inválido dentro do
        orçamento do item) e trata o ``403`` intermitente do FNET como
        repetível. Retorna ``None`` quando o orçamento se esgota, sem criar
        arquivo e sem interromper os demais documentos.
        """
        url = f"{_URL_DOCUMENTO_PDF}?id={id_documento}"
        logger.info("Baixando PDF do documento %s via %s", id_documento, url)
        resposta = baixar_conteudo(
            url,
            sessao=self._session,
            timeout=_TIMEOUT_DOCUMENTO,
            validar=validar_pdf,
            transitorios_extra=frozenset({403}),
            circuito=circuito,
            cancelar=cancelar,
            sondagem=sondagem,
        )
        if resposta is None:
            logger.warning("Conteúdo não-PDF no documento %s", id_documento)
            return None
        return resposta.content

    def _coletar_paginas_relevantes(
        self: "FundosDocumentosRelevantesMixin",
        id_fnet: str,
        data_inicio: date,
        data_fim: date,
        codigo: int,
    ) -> list[dict]:
        """Coleta os itens brutos de todas as páginas do ``GetReportsRelevants``."""
        resultados: list[dict] = []
        page_number = 1
        while True:
            dados = self._get_json(
                "GetReportsRelevants",
                {
                    "language": "pt-br",
                    "dataInicial": data_inicio.isoformat(),
                    "dataFinal": data_fim.isoformat(),
                    "pageNumber": page_number,
                    "pageSize": _PAGE_SIZE,
                    "idFNET": id_fnet,
                    "typeFund": "FII",
                    "category": codigo,
                },
            )
            itens = dados.get("results") if isinstance(dados, dict) else []
            if isinstance(itens, list):
                resultados.extend(item for item in itens if isinstance(item, dict))
            pagina = dados.get("page", {}) if isinstance(dados, dict) else {}
            total_pages = int(pagina.get("totalPages", 1) or 1) if pagina else 1
            if page_number >= total_pages:
                break
            page_number += 1
        return resultados
