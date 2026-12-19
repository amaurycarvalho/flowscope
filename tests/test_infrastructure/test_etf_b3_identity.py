import base64
import json

import requests

from flowscope.infrastructure.b3.fund_identity_store import JsonFundIdentityStore
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import (
    B3FundosClient,
    CATEGORIAS_ETF,
    CATEGORIAS_ETF_VERSAO,
    TIPOS_ETF,
)
from flowscope.infrastructure.cache import CacheManager


def _decodificar_token(url: str) -> dict:
    token = url.rstrip("/").rsplit("/", 1)[-1]
    return json.loads(base64.b64decode(token).decode("utf-8"))


def _pagina(resultados: list[dict], total: int | None = None) -> dict:
    quantidade = len(resultados) if total is None else total
    return {
        "page": {"pageNumber": 1, "totalRecords": quantidade, "totalPages": 1},
        "results": resultados,
    }


class _RespostaJson:
    def __init__(self, payload: object, status: int = 200) -> None:
        self._payload = payload
        self.status_code = status
        self.headers: dict[str, str] = {}

    def json(self) -> object:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)


class _SessaoFake:
    def __init__(self, respostas: list) -> None:
        self._respostas = list(respostas)
        self.urls: list[str] = []

    def get(self, url: str, **kwargs) -> _RespostaJson:
        self.urls.append(url)
        indice = len(self.urls) - 1
        resposta = self._respostas[min(indice, len(self._respostas) - 1)]
        if isinstance(resposta, Exception):
            raise resposta
        return _RespostaJson(resposta)


class _SessaoPorCategoria:
    def __init__(
        self, por_categoria: dict[str, list[dict]], classes: list[dict]
    ):
        self._por_categoria = por_categoria
        self._classes = classes
        self.urls: list[str] = []

    def get(self, url: str, **kwargs) -> _RespostaJson:
        self.urls.append(url)
        if "GetListFunds" in url:
            payload = _decodificar_token(url)
            resultados = self._por_categoria.get(payload["typeFund"], [])
            return _RespostaJson(_pagina(resultados))
        if "GetListClassFund" in url:
            return _RespostaJson(self._classes)
        return _RespostaJson({"page": {"totalPages": 1}, "results": []})


class TestCategoriasEtf:
    def test_lista_versionada_das_seis_categorias(self):
        assert CATEGORIAS_ETF == (
            "ETF",
            "ETF-RF",
            "ETF-FII",
            "ETF-CRIPTO",
            "ETF-INT-RF",
            "ETF-MOEDA",
        )
        assert TIPOS_ETF is CATEGORIAS_ETF
        assert isinstance(CATEGORIAS_ETF_VERSAO, str)
        assert CATEGORIAS_ETF_VERSAO


class TestResolucaoIdentidadeEtf:
    def _client_para(
        self,
        tmp_path,
        ticker: str,
        categoria: str,
        cnpj: str,
    ):
        raiz = ticker.rstrip("0123456789")
        classes = [
            {
                "id": "admin",
                "idMain": None,
                "fundName": "Fundo administrativo",
                "tradingName": "Fundo: x",
            },
            {
                "id": "fnet",
                "idMain": "admin",
                "fundName": f"{raiz} ETF",
                "tradingName": cnpj,
            },
        ]
        sessao = _SessaoPorCategoria(
            {categoria: [{"acronym": raiz, "id": "primario"}]},
            classes,
        )
        cache = CacheManager(cache_dir=tmp_path)
        return (
            B3FundosClient(cache=cache, session=sessao, retry_delays=(0,)),
            sessao,
            cache,
        )

    def test_etfs_de_cripto_e_bova_resolvidos_por_categoria(self, tmp_path):
        casos = [
            ("HASH11", "ETF-CRIPTO", "38.314.708/0001-90"),
            ("BITH11", "ETF-CRIPTO", "41.256.573/0001-68"),
            ("ETHE11", "ETF-CRIPTO", "41.907.631/0001-76"),
            ("QBTC11", "ETF-CRIPTO", "39.979.022/0001-80"),
            ("BOVA11", "ETF", "00.000.000/0001-00"),
        ]
        for ticker, categoria, cnpj in casos:
            client, sessao, _cache = self._client_para(
                tmp_path / ticker, ticker, categoria, cnpj
            )
            resolucao = client.obter_candidato(ticker)
            assert resolucao.candidato is not None
            assert resolucao.candidato["id"] == "fnet"
            assert resolucao.tipo_fund == categoria
            consultas = [
                _decodificar_token(url)["typeFund"]
                for url in sessao.urls
                if "GetListFunds" in url
            ]
            assert categoria in consultas

    def test_repositorio_persiste_idfnet_tipo_e_cnpj(self, tmp_path):
        client, _sessao, _cache = self._client_para(
            tmp_path, "HASH11", "ETF-CRIPTO", "38.314.708/0001-90"
        )
        store = JsonFundIdentityStore(cache_dir=tmp_path)
        repo = B3FundRepository(client=client, identity_store=store)
        fundo = repo.find_by_ticker("hash11")
        assert fundo is not None
        assert fundo.fnet_id == "fnet"
        registro = store.obter("HASH11")
        assert registro is not None
        assert registro.id_fnet == "fnet"
        assert registro.type_fund == "ETF-CRIPTO"
        assert registro.cnpj == "38314708000190"

    def test_cache_persistido_reutilizado_sem_nova_consulta(self, tmp_path):
        client, sessao, cache = self._client_para(
            tmp_path, "BOVA11", "ETF", "00.000.000/0001-00"
        )
        store = JsonFundIdentityStore(cache_dir=tmp_path)
        repo = B3FundRepository(client=client, identity_store=store)
        assert repo.find_by_ticker("BOVA11") is not None
        primeira = len(sessao.urls)

        outro = B3FundosClient(
            cache=cache,
            session=sessao,
            retry_delays=(0,),
        )
        segunda = B3FundRepository(client=outro, identity_store=store)
        assert segunda.find_by_ticker("BOVA11") is not None
        assert len(sessao.urls) == primeira

    def test_falha_b3_usa_identidade_persistida_e_nao_lanca(self, tmp_path):
        store = JsonFundIdentityStore(cache_dir=tmp_path)
        store.salvar(
            "BITH11",
            id_fnet="fnet",
            primary_id="admin",
            name="BITH ETF",
            trading_name="41.256.573/0001-68",
            cnpj="41256573000168",
            type_fund="ETF-CRIPTO",
        )

        class _Falha:
            def obter_candidato(self, ticker):
                raise requests.ConnectionError("fora do ar")

        repo = B3FundRepository(client=_Falha(), identity_store=store)
        fundo = repo.find_by_ticker("BITH11")
        assert fundo is not None
        assert fundo.fnet_id == "fnet"
        assert fundo.trading_name == "41256573000168"

    def test_falha_b3_sem_identidade_retorna_none(self, tmp_path):
        class _Falha:
            def obter_candidato(self, ticker):
                raise requests.ConnectionError("fora do ar")

        repo = B3FundRepository(
            client=_Falha(),
            identity_store=JsonFundIdentityStore(cache_dir=tmp_path),
        )
        assert repo.find_by_ticker("ETHE11") is None

    def test_resolucao_usa_cache_e_chave_versionada(self, tmp_path):
        client, sessao, cache = self._client_para(
            tmp_path, "QBTC11", "ETF-CRIPTO", "39.979.022/0001-80"
        )
        assert client.resolver_ticker("QBTC11") == "fnet"
        consultas = len(sessao.urls)
        assert consultas > 2
        assert client.resolver_ticker("QBTC11") == "fnet"
        assert len(sessao.urls) == consultas
        chave = client._chave_cache("fund_resolution", "QBTC11")
        assert cache.read_meta(chave) is not None
