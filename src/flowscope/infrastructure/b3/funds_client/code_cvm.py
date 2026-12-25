"""Resolução API-only do codeCVM e do nome de negociação de um ticker na B3."""

import logging
from datetime import UTC, datetime

import requests

from flowscope.domain.cvm import normalizar_cnpj
from flowscope.infrastructure.b3.funds_client.constants import TTL_CODIGO_CVM_DIAS
from flowscope.infrastructure.b3.funds_client.cvm import _normalizar_code_cvm

logger = logging.getLogger(__name__)

#: Tamanho de página usado na consulta de empresas listadas (máximo aceito).
_PAGE_SIZE_EMPRESAS = 120


def _raiz_ticker(ticker: str) -> str:
    """Remove o sufixo numérico do ticker, devolvendo a raiz de negociação."""
    raiz = ticker.strip().upper().rstrip("0123456789")
    return raiz or ticker.strip().upper()


def _registro_da_raiz(
    dados: object, raiz: str, ticker: str | None = None
) -> dict | None:
    """Retorna o registro cuja raiz/identificador corresponde ao ticker."""
    if not isinstance(dados, dict):
        return None
    for item in dados.get("results", []):
        if not isinstance(item, dict):
            continue
        if _registro_coincide(item, raiz, ticker):
            return item
    return None


def _registro_coincide(item: dict, raiz: str, ticker: str | None) -> bool:
    """Indica se o item da B3 representa a raiz/ticker consultado."""
    emissor = str(item.get("issuingCompany") or "").strip().upper()
    alvo = ticker.strip().upper() if ticker else raiz
    if emissor in {raiz, alvo}:
        return True
    for chave in ("ticker", "codigoNegociacao", "symbol", "codigo"):
        valor = str(item.get(chave) or "").strip().upper()
        if valor and valor in {raiz, alvo}:
            return True
    return False


def _campo_texto(item: dict, chaves: tuple[str, ...]) -> str | None:
    """Retorna o primeiro campo textual não vazio do item."""
    for chave in chaves:
        valor = item.get(chave)
        if valor is not None and str(valor).strip():
            return str(valor).strip()
    return None


def _identidade_item(
    item: dict | None, disponivel: bool = True
) -> dict[str, object]:
    """Normaliza os campos de identidade/validação de um item da B3."""
    if item is None:
        return {
            "codeCVM": None,
            "nome": None,
            "typeBDR": None,
            "cnpj": None,
            "segmento": None,
            "isin": None,
            "disponivel": disponivel,
            "encontrado": False,
        }
    codigo = item.get("codeCVM")
    cnpj_texto = _campo_texto(
        item, ("cnpj", "CNPJ", "cnpjCompany", "cnpjCompanhia")
    )
    cnpj = normalizar_cnpj(cnpj_texto) if cnpj_texto else None
    return {
        "codeCVM": (
            _normalizar_code_cvm(str(codigo))
            if codigo is not None and str(codigo).strip()
            else None
        ),
        "nome": _nome_do_registro(item),
        "typeBDR": _campo_texto(
            item, ("typeBDR", "typeBdr", "tipoBDR", "tipo_bdr", "bdrType")
        ),
        "cnpj": cnpj or None,
        "segmento": _campo_texto(
            item,
            (
                "segment",
                "segmento",
                "sector",
                "setor",
                "segmentoAtuacao",
            ),
        ),
        "isin": _campo_texto(
            item, ("isin", "codigoISIN", "codigoIsin", "ISIN")
        ),
        "disponivel": disponivel,
        "encontrado": True,
    }


def _nome_do_registro(item: dict) -> str | None:
    """Extrai o nome de exibição do registro, preferindo ``tradingName``."""
    for chave in ("tradingName", "companyName"):
        valor = item.get(chave)
        if valor is not None and str(valor).strip():
            return str(valor).strip()
    return None


def _total_paginas(dados: object) -> int:
    """Retorna o número de páginas da resposta, com no mínimo 1."""
    pagina = dados.get("page", {}) if isinstance(dados, dict) else {}
    return int(pagina.get("totalPages", 1) or 1) if pagina else 1


def _identidade_de(dados: dict) -> dict[str, object]:
    """Normaliza a identidade de um payload persistido ou remoto."""
    codigo = dados.get("codeCVM")
    codigo = (
        _normalizar_code_cvm(str(codigo))
        if codigo is not None and str(codigo).strip()
        else None
    )
    nome = dados.get("nome")
    cnpj_texto = dados.get("cnpj")
    cnpj = normalizar_cnpj(str(cnpj_texto)) if cnpj_texto else None
    resultado = {
        "codeCVM": codigo,
        "nome": nome if isinstance(nome, str) else None,
        "typeBDR": dados.get("typeBDR"),
        "cnpj": cnpj or None,
        "segmento": dados.get("segmento"),
        "isin": dados.get("isin"),
        "disponivel": dados.get("disponivel", True),
        "encontrado": dados.get("encontrado"),
    }
    if resultado["encontrado"] is None:
        resultado["encontrado"] = any(
            valor is not None
            for chave, valor in resultado.items()
            if chave not in {"disponivel", "encontrado"}
        )
    return resultado


def _identidade_das_aliases(aliases: object) -> dict[str, object]:
    """Reconstrói a identidade da empresa listada a partir dos aliases."""
    mapa: dict[str, str] = {}
    for alias in aliases:  # type: ignore[union-attr]
        if getattr(alias, "vigente_ate", None) is None:
            mapa.setdefault(str(alias.tipo), str(alias.valor))
    resultado = {
        "codeCVM": mapa.get("code_cvm"),
        "nome": mapa.get("nome_exibicao"),
        "typeBDR": mapa.get("tipo_bdr"),
        "cnpj": mapa.get("cnpj"),
        "segmento": mapa.get("segmento"),
        "isin": mapa.get("isin"),
        "disponivel": True,
        "encontrado": bool(mapa),
    }
    return resultado


class FundosCodeCvmMixin:
    """Mixin com resolução de ticker→codeCVM e nome, exclusivamente via API."""

    def resolver_code_cvm(self: "FundosCodeCvmMixin", ticker: str) -> str | None:
        """Resolve o ticker para o ``codeCVM`` na B3, exclusivamente via API.

        Consulta ``GetInitialCompanies`` pela raiz do ticker e retorna ``None``
        para tickers sem código CVM. Em falha de resolução (rede/HTTP após as
        retentativas), serve o último valor persistido quando existir; sem ele,
        retorna ``None`` sem cachear o resultado, de modo que uma nova tentativa
        futura volte a consultar a API.
        """
        return self._identidade_empresa(ticker).get("codeCVM")

    def obter_nome_negociacao(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> str | None:
        """Retorna o nome de exibição da empresa listada, ou ``None``.

        Reaproveita a mesma consulta ``GetInitialCompanies`` (e o mesmo cache)
        usada pela resolução de codeCVM, sem nova fonte de dados.
        """
        return self._identidade_empresa(ticker).get("nome")

    def obter_empresa_listada(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> dict[str, object]:
        """Retorna a identidade da empresa listada, incluindo ``typeBDR``/CNPJ."""
        return self._identidade_empresa(ticker)

    def obter_type_bdr(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> str | None:
        """Retorna o ``typeBDR`` da empresa listada, ou ``None``."""
        valor = self._identidade_empresa(ticker).get("typeBDR")
        return str(valor) if valor else None

    def obter_cnpj_listada(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> str | None:
        """Retorna o CNPJ normalizado da empresa listada, ou ``None``."""
        valor = self._identidade_empresa(ticker).get("cnpj")
        return str(valor) if valor else None

    def _identidade_empresa(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> dict[str, object]:
        """Obtém ``{"codeCVM", "nome"}`` da API, cacheando por 30 dias.

        O resultado só é gravado no cache quando a API respondeu (com ou sem
        correspondência). Uma falha de rede/HTTP NÃO é cacheada; se houver valor
        persistido, ele é servido como fallback sem nova gravação.
        """
        key = self._chave_cache("codecvm", ticker.strip().upper())
        if self._mercado_sqlite() and self._identity_port is not None:
            return self._identidade_empresa_sqlite(ticker, key)

        def _fetch() -> dict[str, object]:
            return self._consultar_empresa_por_api(ticker)

        try:
            payload = self._cache.get_or_fetch(
                key, ttl_days=TTL_CODIGO_CVM_DIAS, fetch_fn=_fetch
            )
        except requests.RequestException:
            persistido = self._cache.read_meta(key)
            if persistido is not None:
                logger.warning(
                    "Falha ao resolver identidade do ticker %s; "
                    "servindo cache persistido",
                    ticker,
                    exc_info=True,
                )
                return _identidade_de(persistido)
            logger.warning(
                "Falha ao resolver identidade do ticker %s", ticker, exc_info=True
            )
            return _identidade_item(None, disponivel=False)
        return _identidade_de(payload)

    def _identidade_empresa_sqlite(
        self: "FundosCodeCvmMixin", ticker: str, key: str
    ) -> dict[str, object]:
        """Pós-cutover: aliases no banco e apenas frescor no cache."""
        persistida = _identidade_das_aliases(
            self._identity_port.obter_aliases(ticker)
        )
        if self._frescor_valido(key, TTL_CODIGO_CVM_DIAS) and persistida[
            "encontrado"
        ]:
            return persistida
        try:
            identidade = self._consultar_empresa_por_api(ticker)
        except requests.RequestException:
            if persistida["encontrado"]:
                return persistida
            logger.warning(
                "Falha ao resolver identidade do ticker %s", ticker, exc_info=True
            )
            return _identidade_item(None, disponivel=False)
        if identidade.get("encontrado"):
            self._salvar_identidade_aliases(ticker, identidade)
            self._cache.write_meta(
                key,
                {
                    "cached_at": datetime.now(UTC).isoformat(),
                    "ticker": ticker.strip().upper(),
                },
            )
        return identidade

    def _salvar_identidade_aliases(
        self: "FundosCodeCvmMixin",
        ticker: str,
        identidade: dict[str, object],
    ) -> None:
        """Grava aliases da empresa listada no registro de instrumentos."""
        aliases = {
            "code_cvm": identidade.get("codeCVM"),
            "nome_exibicao": identidade.get("nome"),
            "tipo_bdr": identidade.get("typeBDR"),
            "cnpj": identidade.get("cnpj"),
            "isin": identidade.get("isin"),
            "segmento": identidade.get("segmento"),
        }
        filtrados = {
            tipo: str(valor)
            for tipo, valor in aliases.items()
            if valor is not None and str(valor).strip()
        }
        if not filtrados:
            return
        self._identity_port.salvar_aliases(
            ticker.strip().upper(),
            filtrados,
            fonte="B3",
            observado_em=datetime.now(UTC).isoformat(),
        )

    def _consultar_empresa_por_api(
        self: "FundosCodeCvmMixin", ticker: str
    ) -> dict[str, object]:
        """Consulta a API de empresas listadas pela raiz de negociação do ticker.

        Usa ``GetInitialCompanies`` filtrando por ``company`` e casa o registro
        cujo ``issuingCompany`` é a raiz do ticker, já que o filtro textual pode
        trazer outras empresas cujo nome contém a raiz.
        """
        raiz = _raiz_ticker(ticker)
        page_number = 1
        while True:
            dados = self._consultar_empresas(raiz, page_number)
            item = _registro_da_raiz(dados, raiz, ticker)
            if item is not None:
                return _identidade_item(item, disponivel=True)
            if page_number >= _total_paginas(dados):
                return _identidade_item(None, disponivel=True)
            page_number += 1

    def _consultar_empresas(
        self: "FundosCodeCvmMixin", raiz: str, page_number: int
    ) -> object:
        """Consulta uma página de empresas listadas filtradas pela raiz."""
        return self._get_listed_json(
            "GetInitialCompanies",
            {
                "language": "pt-br",
                "pageNumber": page_number,
                "pageSize": _PAGE_SIZE_EMPRESAS,
                "company": raiz,
            },
        )
