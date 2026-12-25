import logging
from datetime import date
from decimal import Decimal

from flowscope.application.fundamental_fallback import CompositeFundamentalProvider
from flowscope.application.fundamental_ports import (
    CAMPO_DIVIDEND_YIELD,
    CAMPO_NOME,
    CAMPO_P_VP,
    CAMPOS_FUNDAMENTAIS,
    CampoFundamental,
    FundamentalDataProvider,
    OrigemDados,
)
from flowscope.domain.fii import TickerNaoEncontrado

REFERENCIA = date(2026, 9, 4)


class _Fonte:
    def __init__(self, nome, campos=None, falhar=False):
        self.nome = nome
        self._campos = campos or {}
        self._falhar = falhar
        self.chamadas = 0

    def obter(self, ticker, reference_date):
        self.chamadas += 1
        if self._falhar:
            raise RuntimeError(f"fonte {self.nome} indisponível")
        return self._campos


def _todos_os_campos(fonte: str) -> dict[str, CampoFundamental]:
    return {chave: CampoFundamental(Decimal(1), fonte) for chave in CAMPOS_FUNDAMENTAIS}


class TestProtocolo:
    def test_protocolo_runtime_checkable(self):
        assert isinstance(_Fonte("x"), FundamentalDataProvider)


class TestCompositeFundamentalProvider:
    def test_campo_do_primario_nao_consulta_fallback(self):
        primario = _Fonte("FUNDAMENTUS", _todos_os_campos("FUNDAMENTUS"))
        fallback = _Fonte("CVM", {CAMPO_P_VP: CampoFundamental(Decimal("0.99"), "CVM")})
        composto = CompositeFundamentalProvider([primario, fallback])
        campos = composto.obter("HGBS11", REFERENCIA)
        assert campos[CAMPO_P_VP].fonte == "FUNDAMENTUS"
        assert fallback.chamadas == 0

    def test_campo_ausente_e_buscado_no_fallback_com_origem(self):
        primario = _Fonte(
            "FUNDAMENTUS",
            {
                CAMPO_NOME: CampoFundamental("CSHG Renda Urbana", "FUNDAMENTUS"),
                CAMPO_DIVIDEND_YIELD: CampoFundamental(Decimal("0.079"), "FUNDAMENTUS"),
            },
        )
        fallback = _Fonte("CVM", {CAMPO_P_VP: CampoFundamental(Decimal("0.92"), "CVM")})
        composto = CompositeFundamentalProvider([primario, fallback])
        campos = composto.obter("HGBS11", REFERENCIA)
        assert campos[CAMPO_NOME].fonte == "FUNDAMENTUS"
        assert campos[CAMPO_P_VP].valor == Decimal("0.92")
        assert campos[CAMPO_P_VP].fonte == "CVM"

    def test_falha_do_primario_cai_para_fallback(self):
        primario = _Fonte("FUNDAMENTUS", falhar=True)
        fallback = _Fonte("B3", {CAMPO_NOME: CampoFundamental("Fundo X", "B3")})
        composto = CompositeFundamentalProvider([primario, fallback])
        campos = composto.obter("HGBS11", REFERENCIA)
        assert campos[CAMPO_NOME].fonte == "B3"

    def test_ordem_de_prioridade_configuravel(self):
        fonte_a = _Fonte("A", {CAMPO_P_VP: CampoFundamental(Decimal(1), "A")})
        fonte_b = _Fonte("B", {CAMPO_P_VP: CampoFundamental(Decimal(2), "B")})
        assert CompositeFundamentalProvider([fonte_a, fonte_b]).obter(
            "X", REFERENCIA
        )[CAMPO_P_VP].fonte == "A"
        assert CompositeFundamentalProvider([fonte_b, fonte_a]).obter(
            "X", REFERENCIA
        )[CAMPO_P_VP].fonte == "B"

    def test_valor_none_nao_sobrescreve(self):
        primario = _Fonte("A", {CAMPO_P_VP: CampoFundamental(None, "A")})
        fallback = _Fonte("B", {CAMPO_P_VP: CampoFundamental(Decimal(2), "B")})
        campos = CompositeFundamentalProvider([primario, fallback]).obter(
            "X", REFERENCIA
        )
        assert campos[CAMPO_P_VP].fonte == "B"


class _FonteComResultado(_Fonte):
    def __init__(self, nome, campos=None, origem=OrigemDados.REDE):
        super().__init__(nome, campos)
        self._origem = origem

    def obter_com_resultado(self, ticker, reference_date):
        self.chamadas += 1
        return self._campos, self._origem


class TestAgregacaoResultado:
    def test_origem_rede_do_primario(self):
        campos = {CAMPO_P_VP: CampoFundamental(Decimal("0.9"), "FUNDAMENTUS")}
        primario = _FonteComResultado(
            "FUNDAMENTUS", campos=campos, origem=OrigemDados.REDE
        )
        fallback = _Fonte("CVM")
        _, origem = CompositeFundamentalProvider([primario, fallback]).obter_com_resultado(
            "HGBS11", REFERENCIA
        )
        assert origem is OrigemDados.REDE

    def test_origem_cache(self):
        campos = {CAMPO_P_VP: CampoFundamental(Decimal("0.9"), "FUNDAMENTUS")}
        primario = _FonteComResultado(
            "FUNDAMENTUS", campos=campos, origem=OrigemDados.CACHE
        )
        _, origem = CompositeFundamentalProvider([primario]).obter_com_resultado(
            "HGBS11", REFERENCIA
        )
        assert origem is OrigemDados.CACHE


class _FonteNaoEncontrada(_Fonte):
    def obter(self, ticker, reference_date):
        self.chamadas += 1
        raise TickerNaoEncontrado(ticker)


class TestSeveridadeLog:
    def test_ticker_ausente_loga_info_sem_traceback(self, caplog):
        primario = _FonteNaoEncontrada("FUNDAMENTUS")
        fallback = _Fonte("B3", {CAMPO_NOME: CampoFundamental("Fundo X", "B3")})
        composto = CompositeFundamentalProvider([primario, fallback])
        with caplog.at_level(logging.INFO, logger="flowscope"):
            campos = composto.obter("EXXO34", REFERENCIA)
        assert campos[CAMPO_NOME].fonte == "B3"
        registros = [r for r in caplog.records if r.name == "flowscope"]
        assert registros
        assert all(r.levelno == logging.INFO for r in registros)
        assert all(r.exc_info is None for r in registros)

    def test_falha_inesperada_loga_warning_com_traceback(self, caplog):
        primario = _Fonte("FUNDAMENTUS", falhar=True)
        fallback = _Fonte("B3", {CAMPO_NOME: CampoFundamental("Fundo X", "B3")})
        composto = CompositeFundamentalProvider([primario, fallback])
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            composto.obter("HGBS11", REFERENCIA)
        registros = [r for r in caplog.records if r.name == "flowscope"]
        assert registros
        assert registros[0].levelno >= logging.WARNING
        assert registros[0].exc_info is not None

    def test_fonte_indisponivel_loga_fonte_e_ticker(self, caplog):
        primario = _Fonte("FUNDAMENTUS", falhar=True)
        fallback = _Fonte("B3", {CAMPO_NOME: CampoFundamental("Fundo X", "B3")})
        composto = CompositeFundamentalProvider([primario, fallback])
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            campos = composto.obter("HGBS11", REFERENCIA)
        assert campos[CAMPO_NOME].fonte == "B3"
        assert "FUNDAMENTUS" in caplog.text
        assert "HGBS11" in caplog.text


class _FonteDesfecho(_Fonte):
    def __init__(self, nome, campos=None, desfecho=None, origem=OrigemDados.REDE):
        super().__init__(nome, campos)
        self._desfecho = desfecho
        self._origem = origem

    def obter_com_desfecho(self, ticker, reference_date):
        from flowscope.application.fundamental_aquisicao import (
            desfecho_de_campos,
        )

        self.chamadas += 1
        desfecho = self._desfecho or desfecho_de_campos(
            self._campos, self.nome
        )
        return self._campos, self._origem, desfecho


class TestDesfechoAquisicaoComposto:
    def _conexao(self, nome):
        from flowscope.application.fundamental_aquisicao import (
            CategoriaFalha,
            DesfechoAquisicao,
        )

        return DesfechoAquisicao.falha(nome, CategoriaFalha.CONEXAO)

    def test_contribuicao_total(self):
        fonte = _FonteDesfecho(
            "FUNDAMENTUS",
            {CAMPO_NOME: CampoFundamental("Fundo", "FUNDAMENTUS")},
        )
        _, _, desfecho = CompositeFundamentalProvider(
            [fonte]
        ).obter_com_desfecho("HGBS11", REFERENCIA)
        assert desfecho.contribuicao_utilizavel is True
        assert desfecho.falhas == ()
        assert desfecho.fontes_tentadas == ("FUNDAMENTUS",)
        assert desfecho.indisponibilidade_total_conexao is False

    def test_contribuicao_parcial_com_primaria_falhando(self):
        primaria = _FonteDesfecho(
            "FUNDAMENTUS", desfecho=self._conexao("FUNDAMENTUS")
        )
        fallback = _FonteDesfecho(
            "B3", {CAMPO_NOME: CampoFundamental("Fundo", "B3")}
        )
        campos, _, desfecho = CompositeFundamentalProvider(
            [primaria, fallback]
        ).obter_com_desfecho("HGBS11", REFERENCIA)
        assert campos[CAMPO_NOME].fonte == "B3"
        assert desfecho.contribuicao_utilizavel is True
        assert desfecho.falhas
        assert desfecho.indisponibilidade_total_conexao is False

    def test_todas_falham_por_conexao(self):
        primaria = _FonteDesfecho(
            "FUNDAMENTUS", desfecho=self._conexao("FUNDAMENTUS")
        )
        fallback = _FonteDesfecho("CVM", desfecho=self._conexao("CVM"))
        _, _, desfecho = CompositeFundamentalProvider(
            [primaria, fallback]
        ).obter_com_desfecho("HGBS11", REFERENCIA)
        assert desfecho.contribuicao_utilizavel is False
        assert desfecho.indisponibilidade_total_conexao is True

    def test_falhas_nao_conexao_nao_geram_indisponibilidade(self):
        from flowscope.application.fundamental_aquisicao import (
            CategoriaFalha,
            DesfechoAquisicao,
        )

        primaria = _FonteDesfecho(
            "FUNDAMENTUS",
            desfecho=DesfechoAquisicao.falha(
                "FUNDAMENTUS", CategoriaFalha.TICKER_INEXISTENTE
            ),
        )
        _, _, desfecho = CompositeFundamentalProvider(
            [primaria]
        ).obter_com_desfecho("XPTO11", REFERENCIA)
        assert desfecho.indisponibilidade_total_conexao is False

    def test_causas_mistas_nao_geram_indisponibilidade(self):
        from flowscope.application.fundamental_aquisicao import (
            CategoriaFalha,
            DesfechoAquisicao,
        )

        primaria = _FonteDesfecho(
            "FUNDAMENTUS", desfecho=self._conexao("FUNDAMENTUS")
        )
        fallback = _FonteDesfecho(
            "CVM",
            desfecho=DesfechoAquisicao.falha(
                "CVM", CategoriaFalha.LAYOUT
            ),
        )
        _, _, desfecho = CompositeFundamentalProvider(
            [primaria, fallback]
        ).obter_com_desfecho("HGBS11", REFERENCIA)
        assert desfecho.indisponibilidade_total_conexao is False


class TestFronteiraAplicacao:
    def test_aplicacao_nao_importa_infraestrutura(self):
        from pathlib import Path

        raiz = Path(__file__).resolve().parents[2] / "src" / "flowscope"
        for nome in (
            "fundamental_aquisicao.py",
            "fundamental_cache_policy.py",
            "fundamental_fallback.py",
            "fundamental_analysis.py",
        ):
            fonte = (raiz / "application" / nome).read_text(encoding="utf-8")
            assert "flowscope.infrastructure" not in fonte
