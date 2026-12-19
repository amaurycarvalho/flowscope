"""Testes do extrator de arquivo com orçamento de tempo.

Rodam em qualquer máquina: usam o PDF pequeno de fixture do repositório e o
auxiliar puro de acumulação (independente de PDF real). Não dependem do PDF
patológico que motivou a change.
"""

import base64
import inspect
import logging
import multiprocessing
from io import BytesIO
from pathlib import Path

import pypdf

from flowscope.application import extracao_orcada
from flowscope.application.document_preview import (
    SELETOR_CONTEUDO_DETALHE,
    ExtracaoTexto,
    StatusExtracao,
)
from flowscope.application.extracao_orcada import (
    EXTRACAO_PAGINA_TIMEOUT_S,
    EXTRACAO_TIMEOUT_S,
    extrair_arquivo_com_orcamento,
    extrair_pdf_com_orcamento,
)
from flowscope.presentation.gui.background.manager import LIMITE_INATIVIDADE_S

_FIXTURE_PDF = (
    Path(__file__).resolve().parent.parent
    / "fixtures"
    / "b3"
    / "bdr_aviso_exxo.pdf.b64"
)


def _pdf_com_texto() -> bytes:
    return base64.b64decode(_FIXTURE_PDF.read_text(encoding="ascii"))


def _pdf_cifrado(senha: str) -> bytes:
    leitor = pypdf.PdfReader(BytesIO(_pdf_com_texto()))
    escritor = pypdf.PdfWriter()
    for pagina in leitor.pages:
        escritor.add_page(pagina)
    escritor.encrypt(senha)
    buffer = BytesIO()
    escritor.write(buffer)
    return buffer.getvalue()


def _pdf_vazio() -> bytes:
    escritor = pypdf.PdfWriter()
    escritor.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    escritor.write(buffer)
    return buffer.getvalue()


class _RelogioFake:
    def __init__(self) -> None:
        self.t = 0.0

    def agora(self) -> float:
        return self.t


class _FonteRoteirizada:
    """Fonte de mensagens que devolve um roteiro e depois ``None`` (timeout)."""

    def __init__(self, mensagens: list[tuple]) -> None:
        self._mensagens = list(mensagens)

    def ler(self, _timeout: float) -> tuple | None:
        if not self._mensagens:
            return None
        return self._mensagens.pop(0)


class _ConexaoFake:
    def __init__(self) -> None:
        self.mensagens: list[tuple] = []

    def send(self, mensagem: tuple) -> None:
        self.mensagens.append(mensagem)


class _PaginaTeste:
    def __init__(self, texto: str = "", erro: bool = False) -> None:
        self._texto = texto
        self._erro = erro

    def extract_text(self) -> str:
        if self._erro:
            raise RuntimeError("página ilegível")
        return self._texto


class _LeitorTeste:
    def __init__(self, paginas: list[_PaginaTeste]) -> None:
        self.pages = paginas


class TestAuxiliarPuro:
    def test_consumir_acumula_ate_o_fim(self):
        fonte = _FonteRoteirizada(
            [
                (extracao_orcada._ABERTURA, 3),
                (extracao_orcada._INICIO_PAGINA, 0),
                (extracao_orcada._PAGINA, 0, "boa", False),
                (extracao_orcada._INICIO_PAGINA, 1),
                (extracao_orcada._PAGINA, 1, "", True),
                (extracao_orcada._FIM,),
            ]
        )
        acumulado = extracao_orcada._consumir(
            fonte, 10.0, _RelogioFake().agora
        )
        assert acumulado.concluiu is True
        assert acumulado.total_paginas == 3
        assert acumulado.paginas == ((0, "boa", False), (1, "", True))

    def test_consumir_estouro_preserva_textos(self):
        fonte = _FonteRoteirizada(
            [
                (extracao_orcada._ABERTURA, 2),
                (extracao_orcada._INICIO_PAGINA, 0),
                (extracao_orcada._PAGINA, 0, "primeira", False),
            ]
        )
        acumulado = extracao_orcada._consumir(
            fonte, 10.0, _RelogioFake().agora
        )
        assert acumulado.concluiu is False
        assert acumulado.paginas == ((0, "primeira", False),)

    def test_consumir_resultado_prevalece(self):
        fonte = _FonteRoteirizada(
            [(extracao_orcada._RESULTADO, "", StatusExtracao.FALHA.value, 0)]
        )
        acumulado = extracao_orcada._consumir(
            fonte, 10.0, _RelogioFake().agora
        )
        assert acumulado.concluiu is True
        assert acumulado.resultado is not None
        assert acumulado.resultado.status is StatusExtracao.FALHA

    def test_consumir_adiar_pagina_lenta_apos_inicio(self):
        fonte = _FonteRoteirizada(
            [
                (extracao_orcada._ABERTURA, 2),
                (extracao_orcada._INICIO_PAGINA, 0),
            ]
        )
        acumulado = extracao_orcada._consumir(
            fonte, 10.0, _RelogioFake().agora, timeout_pagina=5.0
        )
        assert acumulado.concluiu is False
        assert acumulado.adiada == 0

    def test_consumir_sem_marcador_de_inicio_nao_adia(self):
        fonte = _FonteRoteirizada([(extracao_orcada._ABERTURA, 2)])
        acumulado = extracao_orcada._consumir(
            fonte, 10.0, _RelogioFake().agora, timeout_pagina=5.0
        )
        assert acumulado.adiada is None

    def test_protocolo_transmite_indices_selecionados_na_ordem(self):
        leitor = _LeitorTeste(
            [
                _PaginaTeste("p0"),
                _PaginaTeste("p1"),
                _PaginaTeste("p2"),
            ]
        )
        conexao = _ConexaoFake()
        extracao_orcada._transmitir_leitor(leitor, None, (2, 0), conexao)
        assert conexao.mensagens == [
            (extracao_orcada._ABERTURA, 3),
            (extracao_orcada._INICIO_PAGINA, 2),
            (extracao_orcada._PAGINA, 2, "p2", False),
            (extracao_orcada._INICIO_PAGINA, 0),
            (extracao_orcada._PAGINA, 0, "p0", False),
            (extracao_orcada._FIM,),
        ]

    def test_filho_de_arquivo_usa_file_handle(self, tmp_path, monkeypatch):
        caminho = tmp_path / "doc.pdf"
        caminho.write_bytes(_pdf_com_texto())

        def _proibido(*_args, **_kwargs):
            raise AssertionError("read_bytes não deve ser usado no filho")

        monkeypatch.setattr(Path, "read_bytes", _proibido)
        monkeypatch.setattr(
            extracao_orcada, "_configurar_log_pypdf", lambda: None
        )
        conexao = _ConexaoFake()
        extracao_orcada._extrair_pdf_filho(
            str(caminho), None, None, conexao
        )
        tipos = [mensagem[0] for mensagem in conexao.mensagens]
        assert extracao_orcada._ABERTURA in tipos
        assert extracao_orcada._FIM in tipos
        assert any(
            mensagem[0] == extracao_orcada._PAGINA
            for mensagem in conexao.mensagens
        )


class TestAdiamentoERetentativa:
    def _resultado(self, sessao, *, timeout=10.0, timeout_pagina=5.0, relogio=None):
        relogio = relogio or _RelogioFake()
        return extracao_orcada._executar_passadas(
            sessao, timeout, timeout_pagina, relogio.agora
        )

    def test_pagina_lenta_nao_bloqueia_paginas_leves_seguintes(self):
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=((0, "1", False),),
                    total_paginas=4,
                    adiada=1,
                )
            if indices == (2, 3):
                return extracao_orcada._Acumulado(
                    paginas=((2, "3", False), (3, "4", False)),
                    total_paginas=4,
                    concluiu=True,
                )
            if indices == (1,):
                return extracao_orcada._Acumulado(
                    paginas=((1, "2", False),),
                    total_paginas=4,
                    concluiu=True,
                )
            raise AssertionError(f"índices inesperados: {indices}")

        resultado = self._resultado(sessao)
        assert chamadas == [None, (2, 3), (1,)]
        assert resultado.status is StatusExtracao.OK
        assert resultado.texto == "1\n2\n3\n4"
        assert resultado.paginas_com_falha == 0

    def test_pagina_adiada_sucede_na_tentativa_final(self):
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=(), total_paginas=1, adiada=0
                )
            if indices == (0,):
                return extracao_orcada._Acumulado(
                    paginas=((0, "recuperada", False),),
                    total_paginas=1,
                    concluiu=True,
                )
            raise AssertionError(f"índices inesperados: {indices}")

        resultado = self._resultado(sessao)
        assert chamadas == [None, (0,)]
        assert resultado.status is StatusExtracao.OK
        assert resultado.texto == "recuperada"

    def test_pagina_adiada_falha_de_novo_conta_falha(self):
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=((0, "leve", False),),
                    total_paginas=2,
                    adiada=1,
                )
            if indices == (1,):
                return extracao_orcada._Acumulado(
                    paginas=((1, "", True),),
                    total_paginas=2,
                    concluiu=True,
                )
            raise AssertionError(f"índices inesperados: {indices}")

        resultado = self._resultado(sessao)
        assert chamadas == [None, (1,)]
        assert resultado.status is StatusExtracao.PARCIAL
        assert resultado.texto == "leve"
        assert resultado.paginas_com_falha == 1

    def test_timeout_no_retry_conta_falha_sem_nova_rodada(self):
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=((0, "leve", False),),
                    total_paginas=2,
                    adiada=1,
                )
            if indices == (1,):
                return extracao_orcada._Acumulado(
                    total_paginas=2, adiada=1
                )
            raise AssertionError(f"índices inesperados: {indices}")

        resultado = self._resultado(sessao)
        assert chamadas == [None, (1,)]
        assert resultado.status is StatusExtracao.PARCIAL
        assert resultado.paginas_com_falha == 1

    def test_orcamento_termina_antes_da_tentativa_final(self):
        relogio = _RelogioFake()
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            relogio.t = 10.0
            return extracao_orcada._Acumulado(
                paginas=((0, "leve", False),),
                total_paginas=2,
                adiada=1,
            )

        resultado = self._resultado(sessao, relogio=relogio)
        assert chamadas == [None]
        assert resultado.status is StatusExtracao.PARCIAL
        assert resultado.texto == "leve"
        assert resultado.paginas_com_falha == 1

    def test_falha_de_retry_nunca_resulta_sem_texto(self):
        def sessao(indices, _restante, _limite):
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=((0, "", False),),
                    total_paginas=2,
                    adiada=1,
                )
            return extracao_orcada._Acumulado(
                total_paginas=2, adiada=1
            )

        resultado = self._resultado(sessao)
        assert resultado.status is StatusExtracao.FALHA
        assert resultado.status is not StatusExtracao.SEM_TEXTO

    def test_retry_recebe_fatia_justa_do_orcamento_restante(self):
        relogio = _RelogioFake()
        fatias: list[tuple[float, float]] = []
        adiou_2 = {"feito": False}

        def sessao(indices, restante, limite):
            if indices is None:
                return extracao_orcada._Acumulado(
                    total_paginas=3, adiada=1
                )
            if indices == (2,) and not adiou_2["feito"]:
                adiou_2["feito"] = True
                return extracao_orcada._Acumulado(
                    total_paginas=3, adiada=2
                )
            fatias.append((restante, limite))
            relogio.t += restante
            return extracao_orcada._Acumulado(
                paginas=((indices[0], "ok", False),),
                total_paginas=3,
                concluiu=True,
            )

        resultado = self._resultado(sessao, relogio=relogio)
        assert resultado.status is StatusExtracao.OK
        assert fatias == [(5.0, 5.0), (5.0, 5.0)]

    def test_falha_rapida_nao_e_adiada(self):
        chamadas: list[tuple[int, ...] | None] = []

        def sessao(indices, _restante, _limite):
            chamadas.append(indices)
            return extracao_orcada._Acumulado(
                paginas=((0, "", True), (1, "ok", False)),
                total_paginas=2,
                concluiu=True,
            )

        resultado = self._resultado(sessao)
        assert chamadas == [None]
        assert resultado.status is StatusExtracao.PARCIAL
        assert resultado.paginas_com_falha == 1

    def test_ordem_original_com_pagina_adiada_no_meio(self):
        def sessao(indices, _restante, _limite):
            if indices is None:
                return extracao_orcada._Acumulado(
                    paginas=((0, "1", False),),
                    total_paginas=4,
                    adiada=1,
                )
            if indices == (2, 3):
                return extracao_orcada._Acumulado(
                    paginas=((2, "3", False), (3, "4", False)),
                    total_paginas=4,
                    concluiu=True,
                )
            return extracao_orcada._Acumulado(
                paginas=((1, "2", False),),
                total_paginas=4,
                concluiu=True,
            )

        resultado = self._resultado(sessao)
        assert resultado.texto == "1\n2\n3\n4"
        assert resultado.status is StatusExtracao.OK

    def test_pdf_sem_texto_permanece_sem_texto(self):
        def sessao(indices, _restante, _limite):
            return extracao_orcada._Acumulado(
                paginas=((0, "", False),),
                total_paginas=1,
                concluiu=True,
            )

        resultado = self._resultado(sessao)
        assert resultado.status is StatusExtracao.SEM_TEXTO
        assert resultado.paginas_com_falha == 0

    def test_todas_as_paginas_falham_resulta_falha(self):
        def sessao(indices, _restante, _limite):
            return extracao_orcada._Acumulado(
                paginas=((0, "", True), (1, "", True)),
                total_paginas=2,
                concluiu=True,
            )

        resultado = self._resultado(sessao)
        assert resultado.status is StatusExtracao.FALHA
        assert resultado.paginas_com_falha == 2


class TestIntegracao:
    def test_pdf_pequeno_dentro_do_orcamento(self, tmp_path):
        caminho = tmp_path / "doc.pdf"
        caminho.write_bytes(_pdf_com_texto())
        resultado = extrair_arquivo_com_orcamento(caminho)
        assert resultado.status is StatusExtracao.OK
        assert resultado.texto.strip()

    def test_extracao_de_arquivo_nao_chama_read_bytes(self, tmp_path, monkeypatch):
        caminho = tmp_path / "doc.pdf"
        caminho.write_bytes(_pdf_com_texto())

        def _proibido(self):
            raise AssertionError("read_bytes não deve ser usado no arquivo")

        monkeypatch.setattr(Path, "read_bytes", _proibido)
        resultado = extrair_arquivo_com_orcamento(caminho)
        assert resultado.status is StatusExtracao.OK

    def test_orcamento_nulo_encerra_o_filho(self, tmp_path):
        caminho = tmp_path / "doc.pdf"
        caminho.write_bytes(_pdf_com_texto())
        antes = set(multiprocessing.active_children())
        resultado = extrair_arquivo_com_orcamento(caminho, timeout=0.0)
        assert resultado.status is StatusExtracao.FALHA
        assert resultado.texto == ""
        novos = set(multiprocessing.active_children()) - antes
        assert novos == set()

    def test_html_eh_imediato(self, tmp_path):
        caminho = tmp_path / "noticia.html"
        caminho.write_text(
            "<html><body><div>Moldura</div>"
            "<pre id='conteudoDetalhe'>Corpo do artigo</pre></body></html>",
            encoding="utf-8",
        )
        resultado = extrair_arquivo_com_orcamento(caminho, SELETOR_CONTEUDO_DETALHE)
        assert resultado.status is StatusExtracao.OK
        assert resultado.texto == "Corpo do artigo"

    def test_senha_repassada_ao_pdf(self, tmp_path):
        caminho = tmp_path / "cifrado.pdf"
        caminho.write_bytes(_pdf_cifrado("segredo"))
        assert (
            extrair_arquivo_com_orcamento(caminho, senha="segredo").status
            is StatusExtracao.OK
        )
        assert (
            extrair_arquivo_com_orcamento(caminho, senha="errada").status
            is StatusExtracao.PROTEGIDO
        )


class TestPreservacaoSemTexto:
    def test_pdf_sem_texto_permanece_sem_texto(self, tmp_path):
        caminho = tmp_path / "vazio.pdf"
        caminho.write_bytes(_pdf_vazio())
        assert (
            extrair_arquivo_com_orcamento(caminho).status
            is StatusExtracao.SEM_TEXTO
        )

    def test_estouro_nao_e_sem_texto(self, tmp_path):
        caminho = tmp_path / "doc.pdf"
        caminho.write_bytes(_pdf_com_texto())
        resultado = extrair_arquivo_com_orcamento(caminho, timeout=0.0)
        assert resultado.status is not StatusExtracao.SEM_TEXTO
        assert resultado.status is StatusExtracao.FALHA


class TestOrcamentoVsWatchdog:
    def test_orcamento_abaixo_do_limite_de_inatividade(self):
        # A extração bloqueia o worker sem progresso; um orçamento >= ao limite
        # de inatividade faria o watchdog encerrar o lote por inatividade.
        assert EXTRACAO_TIMEOUT_S < LIMITE_INATIVIDADE_S

    def test_limite_de_pagina_e_positivo_e_configuravel(self):
        assert EXTRACAO_PAGINA_TIMEOUT_S > 0
        assert (
            inspect.signature(
                extrair_arquivo_com_orcamento
            ).parameters["timeout_pagina"].default
            is None
        )


class TestExtrairPdfEmMemoria:
    def test_pdf_em_memoria_dentro_do_orcamento(self):
        resultado = extrair_pdf_com_orcamento(_pdf_com_texto())
        assert resultado.status is StatusExtracao.OK
        assert resultado.texto.strip()

    def test_orcamento_nulo_encerra_o_filho(self):
        antes = set(multiprocessing.active_children())
        resultado = extrair_pdf_com_orcamento(_pdf_com_texto(), timeout=0.0)
        assert resultado.status is StatusExtracao.FALHA
        assert resultado.texto == ""
        novos = set(multiprocessing.active_children()) - antes
        assert novos == set()

    def test_estouro_nao_e_sem_texto(self):
        resultado = extrair_pdf_com_orcamento(_pdf_com_texto(), timeout=0.0)
        assert resultado.status is not StatusExtracao.SEM_TEXTO
        assert resultado.status is StatusExtracao.FALHA

    def test_senha_repassada_ao_pdf_em_memoria(self):
        cifrado = _pdf_cifrado("segredo")
        assert (
            extrair_pdf_com_orcamento(cifrado, senha="segredo").status
            is StatusExtracao.OK
        )
        assert (
            extrair_pdf_com_orcamento(cifrado, senha="errada").status
            is StatusExtracao.PROTEGIDO
        )

    def test_pdf_em_memoria_sem_texto_permanece_sem_texto(self):
        assert (
            extrair_pdf_com_orcamento(_pdf_vazio()).status
            is StatusExtracao.SEM_TEXTO
        )

    def test_orcamento_padrao_abaixo_do_limite_de_inatividade(self):
        padrao = inspect.signature(
            extrair_pdf_com_orcamento
        ).parameters["timeout"].default
        assert padrao == EXTRACAO_TIMEOUT_S
        assert padrao < LIMITE_INATIVIDADE_S


class TestLogPypdf:
    @staticmethod
    def _isolar(monkeypatch):
        logger = logging.getLogger("pypdf")
        monkeypatch.setattr(logger, "handlers", [])
        monkeypatch.setattr(logger, "level", logging.NOTSET)
        monkeypatch.setattr(logger, "propagate", True)
        return logger

    def test_disca_warning_e_grava_error(self, tmp_path, monkeypatch):
        logger = self._isolar(monkeypatch)
        destino = tmp_path / "flowscope.log"

        extracao_orcada._configurar_log_pypdf(destino)
        logger.warning("Ignoring wrong pointing object 1 0 (offset 0)")
        logger.error("falha real do pypdf")
        for handler in list(logger.handlers):
            handler.flush()

        conteudo = destino.read_text(encoding="utf-8")
        assert "Ignoring wrong pointing" not in conteudo
        assert "falha real do pypdf" in conteudo
        assert "ERROR" in conteudo
        for handler in list(logger.handlers):
            handler.close()

    def test_idempotente(self, tmp_path, monkeypatch):
        logger = self._isolar(monkeypatch)
        destino = tmp_path / "flowscope.log"

        extracao_orcada._configurar_log_pypdf(destino)
        extracao_orcada._configurar_log_pypdf(destino)

        arquivos = [
            h for h in logger.handlers if isinstance(h, logging.FileHandler)
        ]
        assert len(arquivos) == 1
        for handler in arquivos:
            handler.close()
