from datetime import date, datetime, timezone
from decimal import Decimal

from flowscope.domain.fii import (
    AnaliseFundamental,
    FonteClassificacao,
    TipoAtivo,
    UltimoDividendo,
)
from flowscope.domain.fii.classification import ClassificacaoAtivo
from flowscope.domain.fii.dividends import TendenciaDividendo
from flowscope.infrastructure.b3.bdr import constants as bdr_constants
from flowscope.infrastructure.b3.bdr.news import _coletar_janela
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.fii.fundamental_history_store import (
    JsonFundamentalHistoryStore,
)

REFERENCIA = date(2026, 12, 18)
AGORA = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


class TestCacheAvisosVersionado:
    def test_chave_inclui_versao_do_parser(self, tmp_path):
        cache = CacheManager(cache_dir=tmp_path)
        chamadas = {"n": 0}

        def coletar(*_args):
            chamadas["n"] += 1
            return [{"idNoticia": chamadas["n"], "titulo": "X (EXXO) - Aviso aos Acionistas"}]

        itens = _coletar_janela(
            coletar,
            "EXXO",
            date(2026, 1, 1),
            date(2026, 1, 31),
            cache,
        )
        assert chamadas["n"] == 1
        assert itens
        arquivos = [caminho.name for caminho in tmp_path.iterdir()]
        assert any(bdr_constants.PARSER_VERSION in nome for nome in arquivos)
        assert any(bdr_constants.CHAVE_AVISOS in nome for nome in arquivos)

    def test_chave_legada_sem_versao_e_ignorada(self, tmp_path):
        cache = CacheManager(cache_dir=tmp_path)
        cache.write_meta(
            f"bdr_noticias_18_EXXO_2026-01-01_2026-01-31",
            {
                "cached_at": datetime.now(timezone.utc).isoformat(),
                "itens": [{"idNoticia": 999, "titulo": "LEGADO"}],
            },
        )
        chamadas = []

        def coletar(*_args):
            chamadas.append(1)
            return [{"idNoticia": 1, "titulo": "NOVO (EXXO) - Aviso aos Acionistas"}]

        itens = _coletar_janela(
            coletar,
            "EXXO",
            date(2026, 1, 1),
            date(2026, 1, 31),
            cache,
        )
        assert len(chamadas) == 1
        assert [item["idNoticia"] for item in itens] == [1]

    def test_mudanca_de_versao_invalida_cache(self, tmp_path, monkeypatch):
        cache = CacheManager(cache_dir=tmp_path)
        chamadas = []

        def coletar(*_args):
            chamadas.append(1)
            return [{"idNoticia": len(chamadas), "titulo": "X (EXXO) - Aviso aos Acionistas"}]

        primeira = _coletar_janela(
            coletar, "EXXO", date(2026, 1, 1), date(2026, 1, 31), cache
        )
        assert primeira[0]["idNoticia"] == 1
        monkeypatch.setattr(
            "flowscope.infrastructure.b3.bdr.news.PARSER_VERSION", "bdr-3"
        )
        segunda = _coletar_janela(
            coletar, "EXXO", date(2026, 1, 1), date(2026, 1, 31), cache
        )
        assert len(chamadas) == 2
        assert segunda[0]["idNoticia"] == 2


def _analise(ticker: str, tipo: TipoAtivo) -> AnaliseFundamental:
    return AnaliseFundamental(
        ticker=ticker,
        nome=ticker,
        classificacao=ClassificacaoAtivo(
            ticker=ticker,
            tipo=tipo,
            sub_tipo=None,
            fonte=FonteClassificacao.VALIDADA,
        ),
        ultimo_dividendo=UltimoDividendo(
            data_com=None,
            valor=None,
            valor_anterior=None,
            tendencia=TendenciaDividendo.N_A,
        ),
        dividendos_12m_por_cota=None,
        metricas=None,
        cotacao=Decimal("10"),
    )


class TestObservacaoPersistidaBdrVersionada:
    def test_observacao_de_versao_anterior_nao_e_reutilizada(self, tmp_path):
        antigo = JsonFundamentalHistoryStore(
            cache_dir=tmp_path,
            now=lambda: AGORA,
            bdr_parser_version="bdr-1",
        )
        antigo.registrar("EXXO34", REFERENCIA, _analise("EXXO34", TipoAtivo.BDR))
        atual = JsonFundamentalHistoryStore(cache_dir=tmp_path, now=lambda: AGORA)
        assert atual.obter("EXXO34", REFERENCIA) is None

    def test_observacao_da_versao_atual_e_reutilizada(self, tmp_path):
        store = JsonFundamentalHistoryStore(cache_dir=tmp_path, now=lambda: AGORA)
        analise = _analise("EXXO34", TipoAtivo.BDR)
        store.registrar("EXXO34", REFERENCIA, analise)
        assert store.obter("EXXO34", REFERENCIA) == analise

    def test_observacao_antiga_e_recarregada_ao_recomputar(self, tmp_path):
        antigo = JsonFundamentalHistoryStore(
            cache_dir=tmp_path,
            now=lambda: AGORA,
            bdr_parser_version="bdr-1",
        )
        antigo.registrar("EXXO34", REFERENCIA, _analise("EXXO34", TipoAtivo.BDR))
        atual = JsonFundamentalHistoryStore(cache_dir=tmp_path, now=lambda: AGORA)
        nova = _analise("EXXO34", TipoAtivo.BDR)
        atual.registrar("EXXO34", REFERENCIA, nova)
        assert atual.obter("EXXO34", REFERENCIA) == nova

    def test_observacao_nao_bdr_nao_depende_do_parser_bdr(self, tmp_path):
        store = JsonFundamentalHistoryStore(
            cache_dir=tmp_path,
            now=lambda: AGORA,
            bdr_parser_version="bdr-1",
        )
        analise = _analise("HGBS11", TipoAtivo.FII)
        store.registrar("HGBS11", REFERENCIA, analise)
        atual = JsonFundamentalHistoryStore(cache_dir=tmp_path, now=lambda: AGORA)
        assert atual.obter("HGBS11", REFERENCIA) == analise
