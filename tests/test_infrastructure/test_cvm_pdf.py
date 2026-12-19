"""Testes do download de PDF no visualizador da CVM."""

import base64

import pytest
import requests
import responses

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.infrastructure import download_resiliente
from flowscope.infrastructure.cvm.pdf import (
    CVM_PDF_PAGE_URL,
    CVM_PDF_URL,
    baixar_pdf_cvm,
    conteudo_e_pdf,
    decodificar_pdf,
)
from flowscope.infrastructure.download_resiliente import CircuitoHosts

_PDF = b"%PDF-1.4\nconteudo"


def _pagina(protocolo: str = "1"):
    """Registra o GET da página do visualizador (renovação de sessão)."""
    return (
        f"{CVM_PDF_PAGE_URL}?ID={protocolo}",
        {"body": "<html><body></body></html>", "status": 200},
    )


class TestBaixarPdfCvm:
    @responses.activate
    def test_pdf_valido_retorna_bytes(self):
        conteudo = base64.b64encode(_PDF).decode("ascii")
        url, kwargs = _pagina("1510187")
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, json={"d": conteudo}, status=200)
        assert baixar_pdf_cvm("1510187") == _PDF

    @responses.activate
    def test_conteudo_nao_pdf_retorna_none(self):
        conteudo = base64.b64encode(b"<html>erro</html>").decode("ascii")
        url, kwargs = _pagina("1")
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, json={"d": conteudo}, status=200)
        assert baixar_pdf_cvm("1") is None

    @responses.activate
    def test_falha_de_rede_retorna_none(self):
        url, kwargs = _pagina("1")
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, body=requests.ConnectionError("offline"))
        assert baixar_pdf_cvm("1") is None

    @responses.activate
    def test_502_repete_e_retorna_pdf(self):
        conteudo = base64.b64encode(_PDF).decode("ascii")
        url, kwargs = _pagina("1")
        responses.get(url, **kwargs)
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, status=502)
        responses.post(CVM_PDF_URL, json={"d": conteudo}, status=200)
        assert baixar_pdf_cvm("1") == _PDF
        posts = [c for c in responses.calls if c.request.method == "POST"]
        assert len(posts) == 2

    @responses.activate
    def test_403_nao_repete(self):
        url, kwargs = _pagina("1")
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, status=403)
        assert baixar_pdf_cvm("1") is None
        posts = [c for c in responses.calls if c.request.method == "POST"]
        assert len(posts) == 1

    @responses.activate
    def test_cancelamento_propaga_sem_requisitar(self):
        def cancelar():
            raise OperacaoCancelada()

        with pytest.raises(OperacaoCancelada):
            baixar_pdf_cvm("1", cancelar=cancelar)
        assert len(responses.calls) == 0


class TestCircuitoCvm:
    @responses.activate
    def test_falhas_de_conexao_abrem_circuito_por_host(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        circuito = CircuitoHosts()
        url, kwargs = _pagina("1")

        def _falha(_request):
            raise requests.ConnectionError("offline")

        for _ in range(3):
            responses.add_callback(responses.GET, url, callback=_falha)
        assert baixar_pdf_cvm("1", circuito=circuito) is None
        assert len(responses.calls) == 2

        url2, _kwargs2 = _pagina("2")
        for _ in range(3):
            responses.add_callback(responses.GET, url2, callback=_falha)
        assert baixar_pdf_cvm("2", circuito=circuito) is None
        assert len(responses.calls) == 2

    @responses.activate
    def test_http_permanente_nao_abre_circuito(self):
        circuito = CircuitoHosts()
        url, kwargs = _pagina("1")
        responses.get(url, **kwargs)
        responses.post(CVM_PDF_URL, status=404)
        assert baixar_pdf_cvm("1", circuito=circuito) is None
        assert circuito.aberto("www.rad.cvm.gov.br") is False
        conteudo = base64.b64encode(_PDF).decode("ascii")
        url2, kwargs2 = _pagina("2")
        responses.get(url2, **kwargs2)
        responses.post(CVM_PDF_URL, json={"d": conteudo}, status=200)
        assert baixar_pdf_cvm("2", circuito=circuito) == _PDF


class TestDecodificarPdf:
    def test_payload_valido(self):
        conteudo = base64.b64encode(_PDF).decode("ascii")
        assert decodificar_pdf({"d": conteudo}) == _PDF

    def test_sem_campo_retorna_none(self):
        assert decodificar_pdf({"outro": "x"}) is None

    def test_base64_invalido_retorna_none(self):
        assert decodificar_pdf({"d": "nao-base64"}) is None


class TestConteudoEPdf:
    def test_assinatura(self):
        assert conteudo_e_pdf(b"%PDF-1.4") is True
        assert conteudo_e_pdf(b"<html>") is False
