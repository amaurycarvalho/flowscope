"""Testes do helper de download resiliente compartilhado."""

import logging

import pytest
import requests
import responses

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.infrastructure import download_resiliente
from flowscope.infrastructure.download_resiliente import (
    CONNECT_TIMEOUT_S,
    DOWNLOAD_TIMEOUT_S,
    CircuitoHosts,
    _Prazo,
    baixar_conteudo,
    post_renovando_sessao,
    validar_pdf,
)
from flowscope.presentation.gui.background.manager import LIMITE_INATIVIDADE_S

_PDF = b"%PDF-1.7\nconteudo"
_URL = "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1"
_URL_OUTRO = "https://outro.exemplo.com/doc.pdf"
_PAGE = "https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx?ID=1"
_POST = (
    "https://www.rad.cvm.gov.br/ENETWEB/"
    "frmExibirArquivoIPEExterno.aspx/ExibirPDF"
)


class _Relogio:
    def __init__(self, inicio: float = 0.0) -> None:
        self.t = inicio

    def agora(self) -> float:
        return self.t


class _RespostaFake:
    def __init__(self, content: bytes = _PDF, url: str = _URL) -> None:
        self.content = content
        self.url = url

    def raise_for_status(self) -> None:
        return None


class _Resposta404(_RespostaFake):
    def raise_for_status(self) -> None:
        raise requests.HTTPError("404", response=None)


class _SessaoGetFake:
    def __init__(self, acao=None) -> None:
        self.timeouts: list = []
        self.chamadas: list[str] = []
        self._acao = acao

    def get(self, url, timeout=None, headers=None):
        self.timeouts.append(timeout)
        self.chamadas.append(url)
        if self._acao is not None:
            return self._acao(url, timeout)
        return _RespostaFake()


class _SessaoPostFake:
    def __init__(self, relogio: _Relogio | None = None, avanco: float = 0.0):
        self._relogio = relogio
        self._avanco = avanco
        self.methods: list[str] = []

    def get(self, url, timeout=None, headers=None):
        self.methods.append("GET")
        if self._relogio is not None:
            self._relogio.t += self._avanco
        return _RespostaFake(content=b"<html><body>x</body></html>")

    def post(self, url, data=None, timeout=None, headers=None):
        self.methods.append("POST")
        return _RespostaFake(content=b'{"ok": true}')


class TestBaixarConteudo:
    @responses.activate
    def test_conteudo_valido_retorna_resposta(self):
        responses.get(_URL, body=_PDF, status=200)
        resposta = baixar_conteudo(_URL, validar=validar_pdf)
        assert resposta is not None
        assert resposta.content == _PDF

    @responses.activate
    def test_conteudo_invalido_retorna_none(self):
        responses.get(_URL, body="<html>challenge</html>", status=200)
        assert baixar_conteudo(_URL, validar=validar_pdf) is None

    @responses.activate
    def test_conteudo_invalido_repetido_ate_valido(self):
        responses.get(_URL, body="<html>challenge</html>", status=200)
        responses.get(_URL, body=_PDF, status=200)
        resposta = baixar_conteudo(_URL, validar=validar_pdf)
        assert resposta is not None
        assert resposta.content == _PDF
        assert len(responses.calls) == 2

    @responses.activate
    def test_override_403_repetido(self):
        responses.get(_URL, status=403)
        responses.get(_URL, body=_PDF, status=200)
        resposta = baixar_conteudo(
            _URL, validar=validar_pdf, transitorios_extra=frozenset({403})
        )
        assert resposta is not None
        assert len(responses.calls) == 2

    @responses.activate
    def test_sem_override_403_nao_repete(self):
        responses.get(_URL, status=403)
        assert baixar_conteudo(_URL, validar=validar_pdf) is None
        assert len(responses.calls) == 1

    @responses.activate
    def test_segue_iframe_quando_nao_e_pdf(self):
        iframe = "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=2"
        responses.get(
            _URL,
            body=(
                "<html><body>"
                f'<iframe src="{iframe}"></iframe>'
                "</body></html>"
            ),
            status=200,
        )
        responses.get(iframe, body=_PDF, status=200)
        resposta = baixar_conteudo(_URL, validar=validar_pdf, seguir_iframe=True)
        assert resposta is not None
        assert resposta.content == _PDF

    @responses.activate
    def test_orcamento_esgotado_nao_requisita(self):
        assert baixar_conteudo(_URL, timeout_total=0.0) is None
        assert len(responses.calls) == 0

    @responses.activate
    def test_cancelamento_propaga(self):
        def cancelar():
            raise OperacaoCancelada()

        with pytest.raises(OperacaoCancelada):
            baixar_conteudo(_URL, cancelar=cancelar)


class TestPrazoRigido:
    def test_restante_reflete_relogio(self, monkeypatch):
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio.agora)
        prazo = _Prazo(10.0)
        relogio.t = 4.0
        assert prazo.restante() == 6.0

    def test_timeout_da_requisicao_cabe_no_restante(self, monkeypatch):
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio.agora)
        sessao = _SessaoGetFake()
        resposta = baixar_conteudo(
            _URL, sessao=sessao, timeout=30, timeout_total=8.0
        )
        assert resposta is not None
        conexao, leitura = sessao.timeouts[0]
        assert conexao == CONNECT_TIMEOUT_S
        assert leitura == 3.0
        assert conexao + leitura <= 8.0

    def test_restante_pequeno_aborta_sem_requisitar(self, monkeypatch):
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio.agora)
        sessao = _SessaoGetFake()
        resultado = baixar_conteudo(
            _URL, sessao=sessao, timeout=30, timeout_total=3.0
        )
        assert resultado is None
        assert sessao.chamadas == []

    def test_host_sem_conexao_falha_pelo_timeout_de_conexao(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)

        def _falha(_url, _timeout):
            raise requests.ConnectTimeout("sem conexao")

        sessao = _SessaoGetFake(_falha)
        resultado = baixar_conteudo(
            _URL, sessao=sessao, timeout=30, timeout_total=60.0
        )
        assert resultado is None
        assert len(sessao.timeouts) == download_resiliente.TENTATIVAS
        assert all(
            timeout == (CONNECT_TIMEOUT_S, 30) for timeout in sessao.timeouts
        )

    def test_post_aborta_fase_sem_tempo_suficiente(self, monkeypatch):
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio.agora)
        sessao = _SessaoPostFake(relogio, avanco=9.5)
        resultado = post_renovando_sessao(
            _PAGE, _POST, "{}", sessao=sessao, timeout_total=10.0
        )
        assert resultado is None
        assert sessao.methods == ["GET"]

    def test_download_timeout_abaixo_do_watchdog(self):
        assert DOWNLOAD_TIMEOUT_S < LIMITE_INATIVIDADE_S


class TestCircuitoHosts:
    def _circuito(self, relogio):
        return CircuitoHosts(
            relogio=relogio.agora, limite_falhas=2, cooldown=30.0
        )

    def test_abre_apos_falhas_consecutivas(self):
        relogio = _Relogio()
        circuito = self._circuito(relogio)
        assert circuito.permitir("host") is True
        circuito.registrar_falha_conexao("host")
        assert circuito.aberto("host") is False
        circuito.registrar_falha_conexao("host")
        assert circuito.aberto("host") is True
        assert circuito.permitir("host") is False

    def test_expira_apos_cooldown(self):
        relogio = _Relogio()
        circuito = self._circuito(relogio)
        circuito.registrar_falha_conexao("host")
        circuito.registrar_falha_conexao("host")
        relogio.t = 31.0
        assert circuito.aberto("host") is False
        assert circuito.permitir("host") is True

    def test_sondagem_com_sucesso_fecha_circuito(self):
        relogio = _Relogio()
        circuito = self._circuito(relogio)
        circuito.registrar_falha_conexao("host")
        circuito.registrar_falha_conexao("host")
        assert circuito.permitir("host", sondagem=True) is True
        assert circuito.permitir("host", sondagem=True) is False
        circuito.registrar_sucesso("host")
        assert circuito.aberto("host") is False
        assert circuito.permitir("host") is True

    def test_sondagem_com_falha_mantem_circuito_aberto(self):
        relogio = _Relogio()
        circuito = self._circuito(relogio)
        circuito.registrar_falha_conexao("host")
        circuito.registrar_falha_conexao("host")
        assert circuito.permitir("host", sondagem=True) is True
        circuito.registrar_falha_conexao("host")
        assert circuito.aberto("host") is True
        assert circuito.permitir("host", sondagem=True) is False
        assert circuito.permitir("host") is False


class TestCircuitoIntegracao:
    def test_segundo_documento_do_mesmo_host_falha_rapido(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        circuito = CircuitoHosts()

        def _falha(_url, _timeout):
            raise requests.ConnectionError("offline")

        sessao = _SessaoGetFake(_falha)
        assert (
            baixar_conteudo(_URL, sessao=sessao, circuito=circuito) is None
        )
        assert len(sessao.chamadas) == 2
        assert (
            baixar_conteudo(_URL, sessao=sessao, circuito=circuito) is None
        )
        assert len(sessao.chamadas) == 2

    def test_outro_host_nao_e_afetado(self):
        circuito = CircuitoHosts()
        circuito.registrar_falha_conexao("fnet.bmfbovespa.com.br")
        circuito.registrar_falha_conexao("fnet.bmfbovespa.com.br")
        sessao = _SessaoGetFake()
        resposta = baixar_conteudo(_URL_OUTRO, sessao=sessao, circuito=circuito)
        assert resposta is not None
        assert resposta.content == _PDF

    def test_http_permanente_nao_abre_circuito(self):
        circuito = CircuitoHosts()
        sessao = _SessaoGetFake(lambda url, _timeout: _Resposta404(url=url))
        assert (
            baixar_conteudo(
                _URL, sessao=sessao, validar=validar_pdf, circuito=circuito
            )
            is None
        )
        assert circuito.aberto("fnet.bmfbovespa.com.br") is False
        baixar_conteudo(_URL, sessao=sessao, circuito=circuito)
        assert len(sessao.chamadas) == 2

    def test_conteudo_invalido_nao_abre_circuito(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        monkeypatch.setattr(download_resiliente, "TENTATIVAS", 2)
        circuito = CircuitoHosts()
        sessao = _SessaoGetFake(
            lambda url, _timeout: _RespostaFake(
                content=b"<html>x</html>", url=url
            )
        )
        assert (
            baixar_conteudo(
                _URL, sessao=sessao, validar=validar_pdf, circuito=circuito
            )
            is None
        )
        assert circuito.aberto("fnet.bmfbovespa.com.br") is False
        assert len(sessao.chamadas) == 2


class TestCancelamentoEReuniao:
    def test_cancelamento_durante_get_interrompe_antes_do_post(self):
        chamadas = {"n": 0}

        def cancelar():
            chamadas["n"] += 1
            if chamadas["n"] >= 3:
                raise OperacaoCancelada()

        sessao = _SessaoPostFake()
        with pytest.raises(OperacaoCancelada):
            post_renovando_sessao(
                _PAGE, _POST, "{}", sessao=sessao, cancelar=cancelar
            )
        assert sessao.methods == ["GET"]

    def test_cancelamento_durante_post_propaga(self):
        chamadas = {"n": 0}

        def cancelar():
            chamadas["n"] += 1
            if chamadas["n"] >= 6:
                raise OperacaoCancelada()

        sessao = _SessaoPostFake()
        with pytest.raises(OperacaoCancelada):
            post_renovando_sessao(
                _PAGE, _POST, "{}", sessao=sessao, cancelar=cancelar
            )
        assert sessao.methods == ["GET", "POST"]

    def test_cancelamento_entre_tentativas_propaga(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        chamadas = {"n": 0}

        def cancelar():
            chamadas["n"] += 1
            if chamadas["n"] >= 3:
                raise OperacaoCancelada()

        def _falha(_url, _timeout):
            raise requests.ConnectionError("offline")

        sessao = _SessaoGetFake(_falha)
        with pytest.raises(OperacaoCancelada):
            baixar_conteudo(_URL, sessao=sessao, cancelar=cancelar)
        assert len(sessao.chamadas) == 1


class TestDiagnosticoLog:
    def test_timeout_de_conexao_identificado_no_log(self, monkeypatch, caplog):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)

        def _falha(_url, _timeout):
            raise requests.ConnectTimeout("sem conexao")

        sessao = _SessaoGetFake(_falha)
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            assert baixar_conteudo(_URL, sessao=sessao) is None
        assert "Falha de conexão" in caplog.text
        assert "ConnectTimeout" in caplog.text

    def test_orcamento_esgotado_preserva_ultima_causa(
        self, monkeypatch, caplog
    ):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio.agora)

        def _falha(_url, _timeout):
            relogio.t += 7.0
            raise requests.ConnectTimeout("sem conexao")

        sessao = _SessaoGetFake(_falha)
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            resultado = baixar_conteudo(
                _URL, sessao=sessao, timeout_total=10.0
            )
        assert resultado is None
        assert "Orçamento esgotado" in caplog.text
        assert "última causa" in caplog.text
        assert "ConnectTimeout" in caplog.text

    def test_cancelamento_nao_gera_aviso(self, caplog):
        def cancelar():
            raise OperacaoCancelada()

        with caplog.at_level(logging.WARNING, logger="flowscope"):
            with pytest.raises(OperacaoCancelada):
                baixar_conteudo(_URL, cancelar=cancelar)
        assert caplog.text == ""


class TestPostRenovandoSessao:
    @responses.activate
    def test_renova_pagina_apos_falha_do_post(self):
        responses.get(_PAGE, body="<html>1</html>", status=200)
        responses.get(_PAGE, body="<html>2</html>", status=200)
        responses.post(_POST, status=502)
        responses.post(_POST, json={"ok": True}, status=200)
        resposta = post_renovando_sessao(_PAGE, _POST, "{}")
        assert resposta is not None
        metodos = [chamada.request.method for chamada in responses.calls]
        assert metodos == ["GET", "POST", "GET", "POST"]

    @responses.activate
    def test_conteudo_invalido_renova_e_repet(self):
        responses.get(_PAGE, body="<html>x</html>", status=200)
        responses.get(_PAGE, body="<html>x</html>", status=200)
        responses.get(_PAGE, body="<html>x</html>", status=200)
        responses.post(_POST, json={"d": "invalido"}, status=200)
        responses.post(_POST, json={"d": "invalido"}, status=200)
        responses.post(_POST, json={"d": "invalido"}, status=200)
        assert (
            post_renovando_sessao(
                _PAGE, _POST, "{}", validar=lambda _r: False
            )
            is None
        )
        gets = [c for c in responses.calls if c.request.method == "GET"]
        posts = [c for c in responses.calls if c.request.method == "POST"]
        assert len(gets) == 3
        assert len(posts) == 3

    @responses.activate
    def test_pagina_rejeitada_retorna_none(self):
        responses.get(_PAGE, body="<html>captcha</html>", status=200)
        resultado = post_renovando_sessao(
            _PAGE, _POST, "{}", inspectar_pagina=lambda _r: False
        )
        assert resultado is None
        assert len(responses.calls) == 1

    @responses.activate
    def test_orcamento_esgotado_nao_requisita(self):
        assert post_renovando_sessao(_PAGE, _POST, "{}", timeout_total=0.0) is None
        assert len(responses.calls) == 0
