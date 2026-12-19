"""Testes do download do documento vinculado às notícias "Geral"."""

import base64
import json
import logging

import pytest
import requests
import responses

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.application.document_preview import ExtracaoTexto, StatusExtracao
from flowscope.application.extracao_orcada import EXTRACAO_TIMEOUT_S
from flowscope.infrastructure import download_resiliente
from flowscope.infrastructure.b3 import noticias_vinculo
from flowscope.infrastructure.b3.noticias_vinculo import (
    baixar_conteudo_vinculado,
    extrair_url_vinculada,
)


class _Relogio:
    """Relógio controlável para o orçamento total da resolução."""

    def __init__(self, inicio: float = 0.0) -> None:
        self.t = inicio

    def __call__(self) -> float:
        return self.t

_VIEWER_URL = (
    "https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx"
    "?ID=1570300&flnk"
)
_POST_URL = (
    "https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx/ExibirPDF"
)
_CORPO = (
    "VALE (VALE-NM) - Esclarecimentos de questionamentos CVM/B3- 22/09/26\n\n"
    f"{_VIEWER_URL}\n\n(R) = Reapresentacao"
)

_FNET_VIEWER_URL = (
    "https://fnet.bmfbovespa.com.br/fnet/publico/visualizarDocumento"
    "?id=1326844&flnk"
)
_FNET_PDF_URL = (
    "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento"
    "?id=1326844&toolbar=0"
)
_CORPO_FNET = (
    "FII INHF (INHF) Aviso de Modificacao de Oferta - 21/09/26\n\n"
    f"{_FNET_VIEWER_URL}\n\n(R) = Reapresentacao"
)


def _viewer(captcha: str = "N") -> str:
    return (
        "<html><body>"
        f'<input type="hidden" id="hdnHabilitaCaptcha" value="{captcha}">'
        '<iframe id="pdfViewer"></iframe>'
        "</body></html>"
    )


def _viewer_fnet() -> str:
    return (
        "<html><body>"
        '<iframe src="exibirDocumento?id=1326844&toolbar=0"></iframe>'
        '<iframe src="/fnet/publico/visualizarProtocoloDocumentoCVM'
        '?idDocumento=1326844"></iframe>'
        "</body></html>"
    )


def _pdf() -> bytes:
    return b"%PDF-1.7\nconteudo"


def _pdf_b64() -> str:
    return base64.b64encode(_pdf()).decode()


class TestExtrairUrl:
    def test_encontra_url_cvm(self):
        assert extrair_url_vinculada(_CORPO) == _VIEWER_URL

    def test_encontra_url_fnet(self):
        assert extrair_url_vinculada(_CORPO_FNET) == _FNET_VIEWER_URL

    def test_ignora_url_nao_suportada(self):
        assert extrair_url_vinculada("veja https://exemplo.com/doc.pdf") is None

    def test_sem_url(self):
        assert extrair_url_vinculada("texto simples") is None

    def test_texto_vazio(self):
        assert extrair_url_vinculada("") is None


class TestBaixarConteudoVinculado:
    def test_baixa_e_extrai_o_pdf(self, monkeypatch):
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "texto do documento", StatusExtracao.OK
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": _pdf_b64()}),
                status=200,
            )
            resultado = baixar_conteudo_vinculado(_CORPO)
        assert resultado.texto == "texto do documento"

    def test_senha_posicional_e_repassada(self, monkeypatch):
        recebidas: list = []

        def _extrair(_dados, senha=None, timeout=None):
            recebidas.append(senha)
            return ExtracaoTexto("texto do documento", StatusExtracao.OK)

        monkeypatch.setattr(noticias_vinculo, "extrair_pdf_com_orcamento", _extrair)
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": _pdf_b64()}),
                status=200,
            )
            resultado = baixar_conteudo_vinculado(_CORPO, "segredo")
        assert resultado.texto == "texto do documento"
        assert recebidas == ["segredo"]

    def test_pdf_protegido_nao_e_colapsado_em_none(self, monkeypatch):
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "", StatusExtracao.PROTEGIDO
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": _pdf_b64()}),
                status=200,
            )
            resultado = baixar_conteudo_vinculado(_CORPO)
        assert resultado is not None
        assert resultado.status is StatusExtracao.PROTEGIDO

    def test_envia_o_payload_do_webmethod(self):
        capturado: list = []

        def _post_cb(request):
            capturado.append(json.loads(request.body))
            return (200, {}, json.dumps({"d": _pdf_b64()}))

        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add_callback(
                responses.POST, _POST_URL, callback=_post_cb
            )
            baixar_conteudo_vinculado(_CORPO)
        assert capturado == [
            {
                "codigoInstituicao": "2",
                "numeroProtocolo": "1570300",
                "token": "",
                "versaoCaptcha": "",
            }
        ]

    def test_captcha_habilitado_retorna_none(self):
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("S"), status=200)
            assert baixar_conteudo_vinculado(_CORPO) is None
            assert len(rsps.calls) == 1

    def test_erro_de_rede_retorna_none(self):
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, status=500)
            assert baixar_conteudo_vinculado(_CORPO) is None

    def test_timeout_loga_sem_traceback(self, monkeypatch, caplog):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)

        def _estoura(_request):
            raise requests.exceptions.ReadTimeout("simulado")

        with caplog.at_level(logging.WARNING, logger="flowscope"):
            with responses.RequestsMock() as rsps:
                for _ in range(download_resiliente.TENTATIVAS):
                    rsps.add_callback(responses.GET, _VIEWER_URL, _estoura)
                assert baixar_conteudo_vinculado(_CORPO) is None
        assert "Falha ao resolver PDF da CVM" in caplog.text
        assert "ReadTimeout" in caplog.text
        assert "Traceback" not in caplog.text

    def test_resposta_erro_do_webmethod_retorna_none(self):
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": ":ERRO:protocolo invalido"}),
                status=200,
            )
            assert baixar_conteudo_vinculado(_CORPO) is None

    def test_resposta_captcha_v2_retorna_none(self):
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST, _POST_URL, body=json.dumps({"d": "V2"}), status=200
            )
            assert baixar_conteudo_vinculado(_CORPO) is None

    def test_sem_url_suportada_retorna_none(self):
        assert baixar_conteudo_vinculado("sem link") is None

    def test_cancelamento_propaga(self):
        def cancelar():
            raise OperacaoCancelada()

        with pytest.raises(OperacaoCancelada):
            baixar_conteudo_vinculado(_CORPO, cancelar=cancelar)


class TestBaixarConteudoFnet:
    def test_segue_iframe_e_extrai_o_pdf(self, monkeypatch):
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "texto do fnet", StatusExtracao.OK
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _FNET_VIEWER_URL, body=_viewer_fnet(), status=200)
            rsps.add(
                responses.GET,
                _FNET_PDF_URL,
                body=_pdf(),
                status=200,
                content_type="application/pdf",
            )
            resultado = baixar_conteudo_vinculado(_CORPO_FNET)
        assert resultado.texto == "texto do fnet"

    def test_visualizador_ja_e_o_pdf(self, monkeypatch):
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto("pdf direto", StatusExtracao.OK),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.GET,
                _FNET_VIEWER_URL,
                body=_pdf(),
                status=200,
                content_type="application/pdf",
            )
            resultado = baixar_conteudo_vinculado(_CORPO_FNET)
        assert resultado.texto == "pdf direto"

    def test_sem_iframe_retorna_none(self):
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.GET,
                _FNET_VIEWER_URL,
                body="<html><body>sem iframe</body></html>",
                status=200,
            )
            assert baixar_conteudo_vinculado(_CORPO_FNET) is None

    def test_retry_apos_falha_temporaria(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "texto recuperado", StatusExtracao.OK
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _FNET_VIEWER_URL, status=500)
            rsps.add(responses.GET, _FNET_VIEWER_URL, body=_viewer_fnet(), status=200)
            rsps.add(
                responses.GET,
                _FNET_PDF_URL,
                body=_pdf(),
                status=200,
                content_type="application/pdf",
            )
            resultado = baixar_conteudo_vinculado(_CORPO_FNET)
        assert resultado.texto == "texto recuperado"

    def test_retry_apos_429(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "texto apos 429", StatusExtracao.OK
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.GET,
                _FNET_VIEWER_URL,
                status=429,
                headers={"Retry-After": "0"},
            )
            rsps.add(responses.GET, _FNET_VIEWER_URL, body=_viewer_fnet(), status=200)
            rsps.add(
                responses.GET,
                _FNET_PDF_URL,
                body=_pdf(),
                status=200,
                content_type="application/pdf",
            )
            resultado = baixar_conteudo_vinculado(_CORPO_FNET)
        assert resultado.texto == "texto apos 429"

    def test_falha_de_rede_retorna_none(self, monkeypatch):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        with responses.RequestsMock() as rsps:
            for _ in range(download_resiliente.TENTATIVAS):
                rsps.add(responses.GET, _FNET_VIEWER_URL, status=500)
            assert baixar_conteudo_vinculado(_CORPO_FNET) is None


class TestOrcamentoTotal:
    def test_sem_orcamento_preserva_comportamento(self, monkeypatch):
        monkeypatch.setattr(
            noticias_vinculo,
            "extrair_pdf_com_orcamento",
            lambda _dados, senha=None, timeout=None: ExtracaoTexto(
                "texto do documento", StatusExtracao.OK
            ),
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": _pdf_b64()}),
                status=200,
            )
            resultado = baixar_conteudo_vinculado(
                _CORPO, timeout_total=None
            )
        assert resultado.texto == "texto do documento"

    def test_orcamento_esgotado_retorna_none_sem_requisicao(
        self, monkeypatch, caplog
    ):
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)
        with caplog.at_level(logging.WARNING, logger="flowscope"):
            with responses.RequestsMock() as rsps:
                resultado = baixar_conteudo_vinculado(
                    _CORPO, timeout_total=0.0
                )
                assert len(rsps.calls) == 0
        assert resultado is None
        assert "Traceback" not in caplog.text

    def test_orcamento_esgotado_aborta_segunda_requisicao(self, monkeypatch):
        relogio = _Relogio()
        monkeypatch.setattr(download_resiliente.time, "monotonic", relogio)
        monkeypatch.setattr(download_resiliente, "ESPERA", 0)

        def _get_cb(_request):
            relogio.t += 100.0
            return (200, {}, _viewer_fnet())

        with responses.RequestsMock() as rsps:
            rsps.add_callback(responses.GET, _FNET_VIEWER_URL, _get_cb)
            resultado = baixar_conteudo_vinculado(
                _CORPO_FNET, timeout_total=50.0
            )
            assert len(rsps.calls) == 1
        assert resultado is None

    def test_parse_do_pdf_recebe_orcamento_restante(self, monkeypatch):
        recebidos: dict = {}

        def _extrair(_dados, senha=None, timeout=None):
            recebidos["timeout"] = timeout
            return ExtracaoTexto("ok", StatusExtracao.OK)

        monkeypatch.setattr(
            noticias_vinculo, "extrair_pdf_com_orcamento", _extrair
        )
        with responses.RequestsMock() as rsps:
            rsps.add(responses.GET, _VIEWER_URL, body=_viewer("N"), status=200)
            rsps.add(
                responses.POST,
                _POST_URL,
                body=json.dumps({"d": _pdf_b64()}),
                status=200,
            )
            baixar_conteudo_vinculado(_CORPO, timeout_total=90.0)
        assert recebidos["timeout"] is not None
        assert 0 < recebidos["timeout"] <= EXTRACAO_TIMEOUT_S

