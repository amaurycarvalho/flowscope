"""Testes de integração da política de cache no caso de uso fundamentalista."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from flowscope.application.fundamental_analysis import FundamentalAnalysisUseCase
from flowscope.application.fundamental_aquisicao import (
    CategoriaFalha,
    DesfechoAquisicao,
)
from flowscope.application.fundamental_cache_policy import hoje_local
from flowscope.application.fundamental_fallback import CompositeFundamentalProvider
from flowscope.application.fundamental_ports import (
    CAMPO_COTACAO,
    CampoFundamental,
    OrigemDados,
)
from flowscope.infrastructure.fii.fundamental_history_store import (
    JsonFundamentalHistoryStore,
)
from tests.test_infrastructure.test_fundamental_history_store import (
    _analise_completa,
)

AGORA = datetime(2026, 9, 15, 12, 0, tzinfo=UTC)
HOJE = hoje_local(AGORA)


class _Repo:
    def obter_nome(self, ticker):
        return None

    def obter_proventos(self, ticker, reference_date):
        return []

    def obter_patrimonio(self, ticker, reference_date):
        return None


class _FonteSpy:
    nome = "FUNDAMENTUS"

    def __init__(self, valor="10"):
        self.campos = {CAMPO_COTACAO: CampoFundamental(Decimal(valor))}
        self.chamadas = 0

    def obter(self, ticker, reference_date):
        self.chamadas += 1
        return self.campos


class _FonteFalha:
    def __init__(
        self,
        nome="FUNDAMENTUS",
        categoria=CategoriaFalha.CONEXAO,
    ):
        self.nome = nome
        self.categoria = categoria
        self.chamadas = 0

    def obter(self, ticker, reference_date):
        return {}

    def obter_com_desfecho(self, ticker, reference_date):
        self.chamadas += 1
        return (
            {},
            OrigemDados.REDE,
            DesfechoAquisicao.falha(self.nome, self.categoria),
        )


class _FonteOk:
    def __init__(self, nome="B3", campos=None):
        self.nome = nome
        self.campos = campos or {
            CAMPO_COTACAO: CampoFundamental(Decimal("5"), "B3")
        }
        self.chamadas = 0

    def obter(self, ticker, reference_date):
        self.chamadas += 1
        return self.campos


def _store(tmp_path, agora=AGORA):
    return JsonFundamentalHistoryStore(cache_dir=tmp_path, now=lambda: agora)


def _caso(store, fonte, now=AGORA):
    return FundamentalAnalysisUseCase(
        _Repo(),
        fundamental_provider=fonte,
        historico_store=store,
        now=lambda: now,
    )


def _completa(ticker="HGBS11", cotacao="999", nome="Fundo"):
    return replace(
        _analise_completa(),
        ticker=ticker,
        cotacao=Decimal(cotacao),
        nome=nome,
        data_referencia=HOJE,
    )


def _envelhecer(tmp_path, ticker, data, horas=25):
    caminho = tmp_path / "fundamentos" / f"{ticker}.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    registro = dados["observacoes"][data.isoformat()]
    registro["fetched_at"] = (
        AGORA - timedelta(hours=horas)
    ).isoformat()
    caminho.write_text(json.dumps(dados), encoding="utf-8")


class TestLeituraPorData:
    def test_passado_com_cache_valido_serve_sem_rede(self, tmp_path):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=1)
        store.registrar("HGBS11", pedido, _completa(cotacao="10"))
        fonte = _FonteSpy("99")
        resultado = _caso(store, fonte).execute(["HGBS11"], pedido)[0]
        assert fonte.chamadas == 0
        assert resultado.cotacao == Decimal("10")

    def test_hoje_dentro_do_ttl_serve_sem_rede(self, tmp_path):
        store = _store(tmp_path)
        store.registrar("HGBS11", HOJE, _completa(cotacao="10"))
        fonte = _FonteSpy("99")
        caso = _caso(store, fonte)
        resultado = caso.execute(["HGBS11"], HOJE)[0]
        assert fonte.chamadas == 0
        assert resultado.cotacao == Decimal("10")
        assert caso.desfecho.erro_conexao is False

    def test_hoje_apos_ttl_recomputa_e_substitui_completa(self, tmp_path):
        store = _store(tmp_path)
        store.registrar("HGBS11", HOJE, _completa(cotacao="999"))
        _envelhecer(tmp_path, "HGBS11", HOJE)
        fonte = _FonteSpy("10")
        caso = _caso(store, fonte)
        resultado = caso.execute(["HGBS11"], HOJE)[0]
        assert fonte.chamadas == 1
        assert resultado.cotacao == Decimal("10")
        assert store.obter("HGBS11", HOJE).cotacao == Decimal("10")
        assert caso.desfecho.erro_conexao is False

    def test_hoje_dentro_do_ttl_nao_sobrescreve_completa(self, tmp_path):
        store = _store(tmp_path)
        store.registrar("HGBS11", HOJE, _completa(cotacao="999"))
        fonte = _FonteSpy("10")
        resultado = _caso(store, fonte).execute(["HGBS11"], HOJE)[0]
        assert fonte.chamadas == 0
        assert resultado.cotacao == Decimal("999")
        assert store.obter("HGBS11", HOJE).cotacao == Decimal("999")


class TestFalhaDeConexao:
    def test_hoje_apos_ttl_com_cache_serve_stale_com_aviso(self, tmp_path):
        store = _store(tmp_path)
        store.registrar("HGBS11", HOJE, _completa(cotacao="999"))
        _envelhecer(tmp_path, "HGBS11", HOJE)
        fonte = _FonteFalha()
        caso = _caso(store, fonte)
        resultado = caso.execute(["HGBS11"], HOJE)[0]
        assert fonte.chamadas == 1
        assert resultado.cotacao == Decimal("999")
        assert caso.desfecho.erro_conexao is True
        assert caso.desfecho.aviso_cache_existente is True
        assert caso.desfecho.data_sugerida is None

    def test_hoje_apos_ttl_sem_cache_sugere_anterior_mais_recente(
        self, tmp_path
    ):
        store = _store(tmp_path)
        anterior = HOJE - timedelta(days=1)
        mais_antiga = HOJE - timedelta(days=4)
        store.registrar("HGBS11", mais_antiga, _completa())
        store.registrar("HGBS11", anterior, _completa())
        caso = _caso(store, _FonteFalha())
        caso.execute(["HGBS11"], HOJE)
        assert caso.desfecho.erro_conexao is True
        assert caso.desfecho.aviso_cache_existente is False
        assert caso.desfecho.data_sugerida == anterior

    def test_passado_sem_cache_sugere_data_mais_proxima(self, tmp_path):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=10)
        store.registrar("HGBS11", HOJE - timedelta(days=11), _completa())
        store.registrar("HGBS11", HOJE - timedelta(days=8), _completa())
        caso = _caso(store, _FonteFalha())
        caso.execute(["HGBS11"], pedido)
        assert caso.desfecho.erro_conexao is True
        assert caso.desfecho.data_sugerida == HOJE - timedelta(days=11)

    def test_sem_candidata_exibe_apenas_erro_de_conexao(self, tmp_path):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=10)
        caso = _caso(store, _FonteFalha())
        caso.execute(["HGBS11"], pedido)
        assert caso.desfecho.erro_conexao is True
        assert caso.desfecho.aviso_cache_existente is False
        assert caso.desfecho.data_sugerida is None

    def test_falha_nao_conexao_nao_sugere_nem_marca_conexao(self, tmp_path):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=10)
        store.registrar("HGBS11", HOJE - timedelta(days=1), _completa())
        fonte = _FonteFalha(categoria=CategoriaFalha.TICKER_INEXISTENTE)
        caso = _caso(store, fonte)
        caso.execute(["HGBS11"], pedido)
        assert caso.desfecho.erro_conexao is False
        assert caso.desfecho.data_sugerida is None

    def test_sucesso_parcial_de_fallback_nao_sugere(self, tmp_path):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=10)
        store.registrar("HGBS11", HOJE - timedelta(days=1), _completa())
        composto = CompositeFundamentalProvider(
            [_FonteFalha(), _FonteOk()]
        )
        caso = _caso(store, composto)
        resultado = caso.execute(["HGBS11"], pedido)[0]
        assert resultado.cotacao == Decimal("5")
        assert caso.desfecho.erro_conexao is False
        assert caso.desfecho.aviso_cache_existente is False
        assert caso.desfecho.data_sugerida is None

    def test_sugestao_exige_cache_valido_para_todos_os_tickers(
        self, tmp_path
    ):
        store = _store(tmp_path)
        pedido = HOJE - timedelta(days=10)
        parcial = HOJE - timedelta(days=9)
        comum = HOJE - timedelta(days=12)
        store.registrar("HGBS11", parcial, _completa("HGBS11"))
        store.registrar("HGBS11", comum, _completa("HGBS11"))
        store.registrar("HGLG11", comum, _completa("HGLG11"))
        caso = _caso(store, _FonteFalha())
        caso.execute(["HGBS11", "HGLG11"], pedido)
        assert caso.desfecho.data_sugerida == comum
