"""Extração de texto com orçamento de tempo por documento.

A extração de PDF é executada em um processo separado para que uma página
patologicamente lenta não bloqueie a operação: o ``pypdf`` é Python puro e uma
chamada travada não pode ser interrompida dentro de uma thread (continua
consumindo o GIL). O processo filho extrai página a página e devolve o texto já
produzido ao pai; ao estourar o orçamento, o filho é encerrado e o resultado é o
texto parcial (``PARCIAL``, ou ``FALHA`` quando nenhuma página produziu texto).

Uma página que exceda um limite suave por página é adiada: o pai encerra o filho
e reinicia outro para as páginas seguintes, preservando as páginas leves. As
adiadas são tentadas uma única vez ao final, com o orçamento restante dividido
de forma justa entre elas. O resultado é montado na ordem original dos índices.

A extração de HTML permanece no processo corrente, sem orçamento de tempo.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Protocol

from flowscope.application.document_preview import (
    ExtracaoTexto,
    StatusExtracao,
    abrir_pdf,
    extrair_arquivo,
    iterar_paginas,
    montar_resultado,
)
from flowscope.log_paths import LOG_DATEFMT, LOG_FORMAT, log_file_path

logger = logging.getLogger("flowscope")

__all__ = [
    "EXTRACAO_PAGINA_TIMEOUT_S",
    "EXTRACAO_TIMEOUT_S",
    "extrair_arquivo_com_orcamento",
    "extrair_pdf_com_orcamento",
]

#: Orçamento de tempo (segundos) de extração por documento. DEVE ficar abaixo do
#: limite de inatividade do job de background (``LIMITE_INATIVIDADE_S``), pois a
#: extração bloqueia o worker sem publicar progresso; do contrário o watchdog
#: encerra o lote por inatividade.
EXTRACAO_TIMEOUT_S = 90.0

#: Limite suave (segundos) para extrair uma única página; excedê-lo adia a página.
EXTRACAO_PAGINA_TIMEOUT_S = 5.0

#: Tempo de carência (segundos) para colher o processo filho após a resposta.
EXTRACAO_GRACA_S = 5.0

#: Marcadores de mensagem trocadas entre o filho e o pai.
_ABERTURA = "abertura"
_INICIO_PAGINA = "inicio_pagina"
_PAGINA = "pagina"
_FIM = "fim"
_RESULTADO = "resultado"


@dataclass(frozen=True)
class _Acumulado:
    """Resultado parcial da leitura das mensagens de uma sessão do filho."""

    paginas: tuple[tuple[int, str, bool], ...] = ()
    total_paginas: int | None = None
    concluiu: bool = False
    resultado: ExtracaoTexto | None = None
    adiada: int | None = None


@dataclass
class _Coleta:
    """Acumula o desfecho da extração entre sessões e retentativas."""

    resultados: dict[int, str] = field(default_factory=dict)
    falhas: int = 0
    adiadas: list[int] = field(default_factory=list)
    total: int | None = None
    interrompeu: bool = False

    def absorver(self: _Coleta, sessao: _Acumulado) -> bool:
        """Absorve os resultados de uma sessão; retorna se houve página."""
        for indice, texto, falhou in sessao.paginas:
            if falhou:
                self.falhas += 1
            else:
                self.resultados[indice] = texto
        if self.total is None:
            self.total = sessao.total_paginas
        return bool(sessao.paginas)


class _FonteMensagens(Protocol):
    """Fonte de mensagens com prazo, injetável para teste."""

    def ler(self: _FonteMensagens, timeout: float) -> tuple | None:
        """Devolve a próxima mensagem ou ``None`` quando o tempo esgota."""
        ...


class _FontePipe:
    """Fonte de mensagens ancorada na ponta de recebimento do ``Pipe``."""

    def __init__(self: _FontePipe, conexao: Connection) -> None:
        self._conexao = conexao

    def ler(self: _FontePipe, timeout: float) -> tuple | None:
        """Recebe a próxima mensagem, aguardando até ``timeout`` segundos."""
        if timeout <= 0:
            return None
        if self._conexao.poll(timeout):
            return self._conexao.recv()
        return None


def extrair_arquivo_com_orcamento(
    caminho: Path,
    seletor: str | None = None,
    senha: str | None = None,
    *,
    timeout: float = EXTRACAO_TIMEOUT_S,
    timeout_pagina: float | None = None,
) -> ExtracaoTexto:
    """Extrai o texto de ``caminho`` limitando a extração de PDF a ``timeout``.

    HTML é extraído no processo corrente. PDF é extraído em um processo
    separado; ao estourar o orçamento, o processo é encerrado e o resultado é o
    texto parcial já produzido (``PARCIAL``, ou ``FALHA`` sem texto). Nunca
    propaga exceção da biblioteca de extração.
    """
    if Path(caminho).suffix.lower() != ".pdf":
        return extrair_arquivo(caminho, seletor, senha)
    limite_pagina = _limite_pagina(timeout_pagina)
    return _extrair_pdf_orcado(Path(caminho), senha, timeout, limite_pagina)


def extrair_pdf_com_orcamento(
    dados: bytes,
    senha: str | None = None,
    *,
    timeout: float = EXTRACAO_TIMEOUT_S,
    timeout_pagina: float | None = None,
) -> ExtracaoTexto:
    """Extrai o texto de um PDF em memória limitando a extração a ``timeout``.

    Espelha :func:`extrair_arquivo_com_orcamento` para conteúdo que não vive em
    um arquivo (documento vinculado baixado). A extração roda em processo
    separado; ao estourar o orçamento, o processo é encerrado e o resultado é o
    texto parcial já produzido (``PARCIAL``, ou ``FALHA`` sem texto). Nunca
    propaga exceção da biblioteca de extração.
    """
    limite_pagina = _limite_pagina(timeout_pagina)
    return _extrair_pdf_orcado_bytes(dados, senha, timeout, limite_pagina)


def _limite_pagina(timeout_pagina: float | None) -> float:
    """Resolve o limite suave por página com o valor padrão configurável."""
    return (
        EXTRACAO_PAGINA_TIMEOUT_S
        if timeout_pagina is None
        else float(timeout_pagina)
    )


def _extrair_pdf_orcado(
    caminho: Path, senha: str | None, timeout: float, timeout_pagina: float
) -> ExtracaoTexto:
    """Executa a extração do PDF em processo separado com prazo rígido."""
    return _executar_orcado(
        _extrair_pdf_filho,
        (str(caminho), senha),
        timeout,
        timeout_pagina,
    )


def _extrair_pdf_orcado_bytes(
    dados: bytes, senha: str | None, timeout: float, timeout_pagina: float
) -> ExtracaoTexto:
    """Executa a extração do PDF em memória em processo separado."""
    return _executar_orcado(
        _extrair_pdf_bytes_filho,
        (dados, senha),
        timeout,
        timeout_pagina,
    )


def _executar_orcado(
    alvo: Callable[..., None],
    argumentos: tuple,
    timeout: float,
    timeout_pagina: float,
) -> ExtracaoTexto:
    """Orquestra as sessões do filho, retentativas e o resultado final."""
    relogio = time.monotonic

    def _sessao(
        indices: tuple[int, ...] | None, restante: float, limite: float
    ) -> _Acumulado:
        return _executar_sessao(
            alvo, argumentos, indices, restante, limite, relogio
        )

    return _executar_passadas(_sessao, timeout, timeout_pagina, relogio)


def _executar_sessao(
    alvo: Callable[..., None],
    argumentos: tuple,
    indices: tuple[int, ...] | None,
    timeout: float,
    timeout_pagina: float,
    relogio: Callable[[], float],
) -> _Acumulado:
    """Dispara uma sessão do processo filho e colhe suas mensagens."""
    contexto = multiprocessing.get_context("spawn")
    receber, enviar = contexto.Pipe(duplex=False)
    processo = contexto.Process(
        target=alvo,
        args=(*argumentos, indices, enviar),
        daemon=True,
    )
    inicio = relogio()
    processo.start()
    enviar.close()
    restante = max(0.0, timeout - (relogio() - inicio))
    try:
        acumulado = _consumir(
            _FontePipe(receber),
            restante,
            relogio,
            timeout_pagina=timeout_pagina,
        )
    except (EOFError, OSError):
        acumulado = _Acumulado()
    finally:
        receber.close()
    _finalizar(processo, forcar=not acumulado.concluiu)
    return acumulado


def _executar_passadas(
    executar_sessao: Callable[
        [tuple[int, ...] | None, float, float], _Acumulado
    ],
    timeout: float,
    timeout_pagina: float,
    relogio: Callable[[], float],
) -> ExtracaoTexto:
    """Executa a primeira passada, retenta adiadas uma vez e monta o resultado."""
    fim = relogio() + timeout
    coleta = _Coleta()
    resultado = _primeira_passada(
        executar_sessao, coleta, fim, timeout_pagina, relogio
    )
    if resultado is not None:
        return resultado
    if coleta.adiadas:
        _retentar_adiadas(executar_sessao, coleta, fim, relogio)
    if coleta.interrompeu:
        coleta.falhas += 1
    textos = [
        coleta.resultados[indice] for indice in sorted(coleta.resultados)
    ]
    return montar_resultado(textos, coleta.falhas)


def _primeira_passada(
    executar_sessao: Callable[
        [tuple[int, ...] | None, float, float], _Acumulado
    ],
    coleta: _Coleta,
    fim: float,
    timeout_pagina: float,
    relogio: Callable[[], float],
) -> ExtracaoTexto | None:
    """Extrai todas as páginas, adiando páginas lentas para a retentativa."""
    pedidos: tuple[int, ...] | None = None
    while True:
        restante = fim - relogio()
        if restante <= 0:
            coleta.interrompeu = True
            return None
        sessao = executar_sessao(pedidos, restante, timeout_pagina)
        if sessao.resultado is not None:
            return sessao.resultado
        coleta.absorver(sessao)
        if sessao.concluiu:
            return None
        if sessao.adiada is None:
            coleta.interrompeu = True
            return None
        coleta.adiadas.append(sessao.adiada)
        pedidos = _indices_restantes(pedidos, sessao.adiada, coleta.total)
        if not pedidos:
            return None


def _indices_restantes(
    pedidos: tuple[int, ...] | None, adiada: int, total: int | None
) -> tuple[int, ...]:
    """Calcula os índices ainda não extraídos após adiar ``adiada``."""
    if pedidos is None:
        if total is None:
            return ()
        base = list(range(total))
    else:
        base = list(pedidos)
    try:
        posicao = base.index(adiada)
    except ValueError:
        return ()
    return tuple(base[posicao + 1 :])


def _retentar_adiadas(
    executar_sessao: Callable[
        [tuple[int, ...] | None, float, float], _Acumulado
    ],
    coleta: _Coleta,
    fim: float,
    relogio: Callable[[], float],
) -> None:
    """Tenta uma única vez cada página adiada, com fatia justa do orçamento."""
    pendentes = list(coleta.adiadas)
    for posicao, indice in enumerate(pendentes):
        restante = fim - relogio()
        if restante <= 0:
            coleta.falhas += 1
            continue
        fatia = restante / (len(pendentes) - posicao)
        sessao = executar_sessao((indice,), fatia, fatia)
        if sessao.resultado is not None:
            coleta.falhas += 1
            continue
        recebeu = coleta.absorver(sessao)
        if not recebeu or sessao.adiada is not None:
            coleta.falhas += 1


def _consumir(
    fonte: _FonteMensagens,
    timeout: float,
    relogio: Callable[[], float],
    *,
    timeout_pagina: float | None = None,
) -> _Acumulado:
    """Acumula as mensagens do filho até o fim ou o estouro do prazo.

    Função pura quanto a I/O: recebe uma fonte de mensagens e um relógio
    injetáveis, o que a torna testável de forma determinística. O limite suave
    por página só passa a contar após o início de uma página.
    """
    paginas: list[tuple[int, str, bool]] = []
    total: int | None = None
    fim = relogio() + timeout
    pagina_atual: int | None = None
    inicio_pagina = 0.0
    while True:
        limite, motivo = _limite_consumo(
            fim, relogio(), pagina_atual, inicio_pagina, timeout_pagina
        )
        if motivo == "global":
            return _Acumulado(tuple(paginas), total, False, None, None)
        if motivo == "pagina_estourada":
            return _Acumulado(tuple(paginas), total, False, None, pagina_atual)
        mensagem = fonte.ler(limite)
        if mensagem is None:
            adiada = pagina_atual if motivo == "adiar" else None
            return _Acumulado(tuple(paginas), total, False, None, adiada)
        resultado = _interpretar_mensagem(mensagem, paginas, total)
        if resultado is not None:
            return resultado
        pagina_atual, inicio_pagina, total = _atualizar_consumo(
            mensagem, pagina_atual, inicio_pagina, total, relogio
        )


def _limite_consumo(
    fim: float,
    agora: float,
    pagina_atual: int | None,
    inicio_pagina: float,
    timeout_pagina: float | None,
) -> tuple[float, str | None]:
    """Calcula o limite de espera e o motivo de eventual esgotamento."""
    restante_global = fim - agora
    if restante_global <= 0:
        return 0.0, "global"
    if pagina_atual is None or timeout_pagina is None:
        return restante_global, None
    restante_pagina = inicio_pagina + timeout_pagina - agora
    if restante_pagina <= 0:
        return restante_global, "pagina_estourada"
    if restante_pagina < restante_global:
        return restante_pagina, "adiar"
    return restante_global, None


def _atualizar_consumo(
    mensagem: tuple,
    pagina_atual: int | None,
    inicio_pagina: float,
    total: int | None,
    relogio: Callable[[], float],
) -> tuple[int | None, float, int | None]:
    """Atualiza o estado de consumo após uma mensagem não terminal."""
    tipo = mensagem[0]
    if tipo == _ABERTURA:
        return pagina_atual, inicio_pagina, int(mensagem[1])
    if tipo == _INICIO_PAGINA:
        return int(mensagem[1]), relogio(), total
    if tipo == _PAGINA:
        return None, inicio_pagina, total
    return pagina_atual, inicio_pagina, total


def _interpretar_mensagem(
    mensagem: tuple,
    paginas: list[tuple[int, str, bool]],
    total: int | None,
) -> _Acumulado | None:
    """Interpreta uma mensagem, devolvendo acumulado quando encerra a sessão."""
    tipo = mensagem[0]
    if tipo == _FIM:
        return _Acumulado(tuple(paginas), total, True)
    if tipo == _RESULTADO:
        _, texto, status, falhas = mensagem
        return _Acumulado(
            tuple(paginas),
            total,
            True,
            ExtracaoTexto(texto, StatusExtracao(status), falhas),
        )
    if tipo == _PAGINA:
        _, indice, texto, falhou = mensagem
        paginas.append((indice, texto, bool(falhou)))
    return None


def _finalizar(processo: BaseProcess, *, forcar: bool) -> None:
    """Colhe o processo filho, encerrando-o antes quando o prazo estourou."""
    if forcar and processo.is_alive():
        processo.terminate()
    processo.join(EXTRACAO_GRACA_S)
    if processo.is_alive():
        processo.kill()
        processo.join(EXTRACAO_GRACA_S)


def _configurar_log_pypdf(caminho: Path | None = None) -> None:
    """Silencia o ``pypdf`` abaixo de ``ERROR`` e grava ``ERROR``+ no log do app.

    O worker separado não herda a configuração de logging do processo principal,
    então configura o logger ``pypdf`` por conta própria: os avisos de
    autorreparo de PDFs malformados deixam de vazar para o ``stderr`` e os erros
    reais ficam auditáveis no arquivo de log. Idempotente: não adiciona um
    segundo handler de arquivo.
    """
    logger_pypdf = logging.getLogger("pypdf")
    logger_pypdf.setLevel(logging.ERROR)
    if any(
        isinstance(handler, logging.FileHandler)
        for handler in logger_pypdf.handlers
    ):
        logger_pypdf.propagate = False
        return
    destino = caminho if caminho is not None else log_file_path()
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = logging.FileHandler(destino, encoding="utf-8")
    except OSError:  # sem log gravável, evita ao menos o vazamento no console
        logger_pypdf.propagate = False
        return
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATEFMT))
    logger_pypdf.addHandler(handler)
    logger_pypdf.propagate = False


def _extrair_pdf_filho(
    caminho: str,
    senha: str | None,
    indices: tuple[int, ...] | None,
    conexao: Connection,
) -> None:
    """Alvo do processo filho: extrai páginas de arquivo por file handle."""
    _configurar_log_pypdf()
    try:
        with open(caminho, "rb") as fluxo:
            if os.fstat(fluxo.fileno()).st_size == 0:
                conexao.send(
                    (_RESULTADO, "", StatusExtracao.SEM_TEXTO.value, 0)
                )
                return
            leitor, erro = abrir_pdf(fluxo, senha)
            _transmitir_leitor(leitor, erro, indices, conexao)
    except OSError:
        conexao.send((_RESULTADO, "", StatusExtracao.FALHA.value, 0))


def _extrair_pdf_bytes_filho(
    dados: bytes,
    senha: str | None,
    indices: tuple[int, ...] | None,
    conexao: Connection,
) -> None:
    """Alvo do processo filho: extrai páginas de um PDF em memória."""
    _configurar_log_pypdf()
    leitor, erro = abrir_pdf(dados, senha)
    _transmitir_leitor(leitor, erro, indices, conexao)


def _transmitir_leitor(
    leitor: object | None,
    erro: ExtracaoTexto | None,
    indices: tuple[int, ...] | None,
    conexao: Connection,
) -> None:
    """Transmita abertura e ``(índice, texto, falhou)`` página a página."""
    if erro is not None:
        conexao.send(
            (_RESULTADO, erro.texto, erro.status.value, erro.paginas_com_falha)
        )
        return
    try:
        total = len(leitor.pages)  # type: ignore[attr-defined]
    except Exception:  # árvore de páginas ilegível
        conexao.send((_RESULTADO, "", StatusExtracao.FALHA.value, 0))
        return
    conexao.send((_ABERTURA, total))
    gerador = iterar_paginas(
        leitor,
        indices,
        ao_iniciar=lambda indice: conexao.send((_INICIO_PAGINA, indice)),
    )
    if gerador is None:
        conexao.send((_RESULTADO, "", StatusExtracao.FALHA.value, 0))
        return
    try:
        for indice, texto, falhou in gerador:
            conexao.send((_PAGINA, indice, texto, falhou))
        conexao.send((_FIM,))
    except Exception:  # falha inesperada ao transmitir as páginas
        logger.warning("Falha ao transmitir páginas do PDF", exc_info=True)
        conexao.send((_RESULTADO, "", StatusExtracao.FALHA.value, 0))
