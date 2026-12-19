"""Download resiliente compartilhado de arquivos (PDF e HTML).

Centraliza a aquisição de arquivos de hosts externos (FNET e rad.cvm.gov.br)
encapsulando: sessão HTTP, resolução de URL (direta ou ``visualizarDocumento``
→ ``iframe``), override de status por ponto de chamada, validação de conteúdo e
um orçamento total por item (deadline) rígido em tempo real. O download de um
item nunca interrompe os demais: ao esgotar o orçamento, obter conteúdo inválido
ou encontrar o circuito do host aberto, a função devolve ``None``.
"""

from __future__ import annotations

import inspect
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from flowscope.infrastructure.http_retry import (
    ConteudoInvalido,
    executar_com_retry,
)

logger = logging.getLogger("flowscope")

#: Timeout de conexão (segundos) de cada requisição.
CONNECT_TIMEOUT_S = 5.0

#: Timeout padrão de leitura de cada requisição (segundos).
TIMEOUT = 30

#: Orçamento total padrão (segundos) por item de download.
DOWNLOAD_TIMEOUT_S = 60.0

#: Número de tentativas por item (o FNET responde de forma intermitente).
TENTATIVAS = 3

#: Espera base (segundos) entre tentativas, multiplicada pela tentativa.
ESPERA = 0.5

#: Número de falhas consecutivas de conexão que abrem o circuito de um host.
LIMITE_FALHAS_CIRCUITO = 2

#: Período (segundos) em que o circuito de um host permanece aberto.
COOLDOWN_CIRCUITO_S = 60.0

#: Trecho do ``iframe`` do FNET que serve o PDF do documento.
_IFRAME_FNET = "exibirDocumento"

#: Cabeçalho padrão das requisições.
_USER_AGENT = "Mozilla/5.0"

#: Motivo do aborto quando o orçamento total do item se esgota.
_MOTIVO_ORCAMENTO = "orçamento de download do item esgotado"


class OrcamentoEsgotado(Exception):
    """O orçamento total do item de download se esgotou."""


class PaginaRejeitada(Exception):
    """A página do visualizador não é utilizável (ex.: captcha habilitado)."""


class HostIndisponivel(Exception):
    """O circuito do host está aberto e bloqueou a requisição."""


@dataclass
class _EstadoHost:
    """Estado de saúde observado de um host externo."""

    falhas_conexao: int = 0
    aberto_ate: float | None = None
    sondagem_usada: bool = False


class CircuitoHosts:
    """Circuito temporário por host externo, com relógio injetável.

    Abre após falhas consecutivas de conexão e bloqueia novas requisições ao
    mesmo host até expirar o cooldown. Enquanto aberto, autoriza no máximo uma
    sondagem por host; sucesso fecha o circuito e falha o mantém aberto.
    """

    def __init__(
        self: CircuitoHosts,
        *,
        relogio: Callable[[], float] | None = None,
        limite_falhas: int = LIMITE_FALHAS_CIRCUITO,
        cooldown: float = COOLDOWN_CIRCUITO_S,
    ) -> None:
        """Inicializa o circuito com relógio e parâmetros configuráveis."""
        self._relogio = relogio if relogio is not None else time.monotonic
        self._limite = limite_falhas
        self._cooldown = cooldown
        self._estados: dict[str, _EstadoHost] = {}

    @staticmethod
    def _chave(host: str) -> str:
        """Normaliza o identificador do host para indexação."""
        return str(host).strip().lower()

    def aberto(self: CircuitoHosts, host: str) -> bool:
        """Indica se o host está bloqueado por circuito aberto."""
        chave = self._chave(host)
        estado = self._estados.get(chave)
        if estado is None or estado.aberto_ate is None:
            return False
        if self._relogio() >= estado.aberto_ate:
            self._estados.pop(chave, None)
            return False
        return True

    def permitir(
        self: CircuitoHosts, host: str, *, sondagem: bool = False
    ) -> bool:
        """Indica se a requisição pode ocorrer, consumindo sondagem se cabível."""
        if not self.aberto(host):
            return True
        if not sondagem:
            return False
        estado = self._estados[self._chave(host)]
        if estado.sondagem_usada:
            return False
        estado.sondagem_usada = True
        return True

    def registrar_falha_conexao(self: CircuitoHosts, host: str) -> None:
        """Registra falha de conexão e abre (ou renova) o circuito."""
        chave = self._chave(host)
        estado = self._estados.get(chave)
        if estado is None:
            estado = _EstadoHost()
            self._estados[chave] = estado
        if estado.aberto_ate is not None:
            estado.aberto_ate = self._relogio() + self._cooldown
            return
        estado.falhas_conexao += 1
        if estado.falhas_conexao >= self._limite:
            estado.aberto_ate = self._relogio() + self._cooldown
            estado.sondagem_usada = False

    def registrar_sucesso(self: CircuitoHosts, host: str) -> None:
        """Fecha o circuito do host após uma resposta recebida."""
        self._estados.pop(self._chave(host), None)


def chamar_com_opcoes(
    funcao: Callable[..., object],
    *argumentos: object,
    **opcoes: object,
) -> object:
    """Chama ``funcao`` repassando apenas opções aceitas pela sua assinatura.

    Preserva compatibilidade com callables injetados (fakes e lambdas) que
    aceitam somente os argumentos posicionais originais.
    """
    try:
        parametros = inspect.signature(funcao).parameters
    except (TypeError, ValueError):
        return funcao(*argumentos, **opcoes)
    aceita_extra = any(
        parametro.kind is inspect.Parameter.VAR_KEYWORD
        for parametro in parametros.values()
    )
    if aceita_extra:
        return funcao(*argumentos, **opcoes)
    filtradas = {
        nome: valor for nome, valor in opcoes.items() if nome in parametros
    }
    return funcao(*argumentos, **filtradas)


class _Prazo:
    """Orçamento total (deadline) compartilhado pelas etapas do download.

    Quando ``timeout_total`` é ``None``, o prazo é ilimitado e cada requisição
    usa o ``timeout`` próprio, preservando o comportamento anterior. Quando
    informado, cada etapa consome o restante do orçamento e é abortada ao
    esgotá-lo.
    """

    def __init__(self: _Prazo, timeout_total: float | None) -> None:
        """Inicializa o prazo a partir de um orçamento total opcional."""
        self._limite = (
            None
            if timeout_total is None
            else time.monotonic() + float(timeout_total)
        )

    def restante(self: _Prazo) -> float | None:
        """Retorna o tempo restante do orçamento, ou ``None`` se ilimitado."""
        if self._limite is None:
            return None
        return max(0.0, self._limite - time.monotonic())

    def esgotado(self: _Prazo) -> bool:
        """Indica se o orçamento total já se esgotou."""
        restante = self.restante()
        return restante is not None and restante <= 0.0

    def efetivo(self: _Prazo, timeout: float) -> float:
        """Retorna o timeout da etapa limitado ao restante do orçamento."""
        restante = self.restante()
        if restante is None:
            return timeout
        return min(timeout, restante)


def validar_pdf(resposta: requests.Response) -> bool:
    """Indica se a resposta contém um PDF (assinatura ``%PDF``)."""
    return resposta.content.lstrip()[:4] == b"%PDF"


def validar_html(resposta: requests.Response) -> bool:
    """Indica se o conteúdo é um HTML minimamente reconhecível."""
    bruto = resposta.content.lstrip()
    return bruto[:1] == b"<" and (
        b"<html" in bruto.lower() or b"<body" in bruto.lower()
    )


def _delays() -> tuple[float, ...]:
    """Sequência de esperas entre tentativas, derivada de ``ESPERA``."""
    return tuple(ESPERA * tentativa for tentativa in range(TENTATIVAS)) or (0.0,)


def _verificar_cancelamento(cancelar: Callable[[], None] | None) -> None:
    """Chama o gancho de cancelamento, quando informado."""
    if cancelar is not None:
        cancelar()


def _checador(
    prazo: _Prazo, cancelar: Callable[[], None] | None
) -> Callable[[], None]:
    """Monta o gancho de cancelamento que também aborta o orçamento esgotado."""

    def _checar() -> None:
        _verificar_cancelamento(cancelar)
        if prazo.esgotado():
            raise OrcamentoEsgotado(_MOTIVO_ORCAMENTO)

    return _checar


def _timeout_da_fase(prazo: _Prazo, timeout: float) -> tuple[float, float]:
    """Calcula ``(conexão, leitura)`` cabendo no restante do orçamento."""
    restante = prazo.restante()
    if restante is None:
        return (CONNECT_TIMEOUT_S, timeout)
    if restante <= 0.0:
        raise OrcamentoEsgotado(_MOTIVO_ORCAMENTO)
    conexao = min(CONNECT_TIMEOUT_S, restante)
    leitura = min(timeout, max(0.0, restante - conexao))
    if leitura <= 0.0:
        raise OrcamentoEsgotado(_MOTIVO_ORCAMENTO)
    return (conexao, leitura)


def _cabecalhos(base: Mapping[str, str] | None) -> dict[str, str]:
    """Combina os cabeçalhos informados com o ``User-Agent`` padrão."""
    return {"User-Agent": _USER_AGENT, **dict(base or {})}


def _host_de(url: str) -> str:
    """Extrai o hostname usado como chave do circuito."""
    partes = urlparse(url)
    return partes.hostname or partes.netloc or ""


def _e_falha_conexao(exc: BaseException) -> bool:
    """Indica se a exceção representa falha de conexão com o host."""
    return isinstance(exc, requests.ConnectionError)


def _requisitar(
    executar: Callable[[], requests.Response],
    url: str,
    circuito: CircuitoHosts | None,
    sondagem: bool,
) -> requests.Response:
    """Executa uma requisição aplicando o circuito e registrando seu desfecho."""
    host = _host_de(url)
    if circuito is not None and not circuito.permitir(host, sondagem=sondagem):
        raise HostIndisponivel(host)
    try:
        resposta = executar()
    except requests.RequestException as exc:
        if circuito is not None and _e_falha_conexao(exc):
            circuito.registrar_falha_conexao(host)
        raise
    if circuito is not None:
        circuito.registrar_sucesso(host)
    return resposta


def _get(
    sessao: requests.Session,
    url: str,
    timeout: float,
    prazo: _Prazo,
    headers: Mapping[str, str],
    *,
    cancelar: Callable[[], None] | None = None,
    circuito: CircuitoHosts | None = None,
    sondagem: bool = False,
) -> requests.Response:
    """Executa um GET sob o orçamento, sinalizando o esgotamento."""
    _verificar_cancelamento(cancelar)
    if prazo.esgotado():
        raise OrcamentoEsgotado(_MOTIVO_ORCAMENTO)
    timeouts = _timeout_da_fase(prazo, timeout)
    resposta = _requisitar(
        lambda: sessao.get(url, timeout=timeouts, headers=dict(headers)),
        url,
        circuito,
        sondagem,
    )
    _verificar_cancelamento(cancelar)
    resposta.raise_for_status()
    _verificar_cancelamento(cancelar)
    return resposta


def _url_do_iframe(resposta: requests.Response) -> str | None:
    """Extrai a URL absoluta do ``iframe`` que serve o documento do FNET."""
    soup = BeautifulSoup(resposta.text, "html.parser")
    for iframe in soup.find_all("iframe", src=True):
        origem = str(iframe.get("src", ""))
        if _IFRAME_FNET in origem:
            return urljoin(resposta.url, origem)
    return None


def _descrever_causa(causa: object) -> str:
    """Formata a última causa observada para o log de orçamento esgotado."""
    if causa is None:
        return "nenhuma"
    if isinstance(causa, BaseException):
        return f"{type(causa).__name__}: {causa}"
    return str(causa)


def _registrar_falha_download(url: str, exc: requests.RequestException) -> None:
    """Registra falha de download distinguindo conexão do restante."""
    if _e_falha_conexao(exc):
        logger.warning(
            "Falha de conexão ao baixar %s: %s: %s",
            url,
            type(exc).__name__,
            exc,
        )
        return
    logger.warning("Falha ao baixar %s: %r", url, exc)


def _registrar_falha_cvm(url: str, exc: requests.RequestException) -> None:
    """Registra falha da CVM distinguindo conexão do restante."""
    if _e_falha_conexao(exc):
        logger.warning(
            "Falha de conexão ao resolver PDF da CVM em %s: %s: %s",
            url,
            type(exc).__name__,
            exc,
        )
        return
    logger.warning("Falha ao resolver PDF da CVM em %s: %r", url, exc)


def baixar_conteudo(
    url: str,
    *,
    sessao: requests.Session | None = None,
    timeout: float = TIMEOUT,
    timeout_total: float | None = DOWNLOAD_TIMEOUT_S,
    prazo: _Prazo | None = None,
    validar: Callable[[requests.Response], bool] | None = None,
    transitorios_extra: frozenset[int] = frozenset(),
    seguir_iframe: bool = False,
    headers: Mapping[str, str] | None = None,
    cancelar: Callable[[], None] | None = None,
    circuito: CircuitoHosts | None = None,
    sondagem: bool = False,
) -> requests.Response | None:
    """Baixa ``url`` com validação de conteúdo e orçamento total por item.

    Quando ``seguir_iframe`` é verdadeiro e a resposta não passa em ``validar``,
    segue o ``iframe`` (``exibirDocumento``) com ``Referer`` antes de nova
    tentativa. ``transitorios_extra`` declara códigos normalmente permanentes
    como repetíveis (ex.: ``403`` do FNET). Retorna ``None`` em falha de rede,
    conteúdo inválido, cancelamento ou orçamento esgotado.
    """
    sessao = sessao or requests.Session()
    prazo = prazo or _Prazo(timeout_total)
    cabecalhos = _cabecalhos(headers)
    valida = validar or (lambda _resposta: True)
    ultima_causa: object = None

    def _validar(resposta: requests.Response) -> bool:
        nonlocal ultima_causa
        if valida(resposta):
            return True
        ultima_causa = "conteúdo inválido"
        return False

    def _tentativa() -> requests.Response:
        nonlocal ultima_causa
        try:
            resposta = _get(
                sessao,
                url,
                timeout,
                prazo,
                cabecalhos,
                cancelar=cancelar,
                circuito=circuito,
                sondagem=sondagem,
            )
            if not seguir_iframe or _validar(resposta):
                return resposta
            alvo = _url_do_iframe(resposta)
            if alvo is None:
                return resposta
            return _get(
                sessao,
                alvo,
                timeout,
                prazo,
                {**cabecalhos, "Referer": url},
                cancelar=cancelar,
                circuito=circuito,
                sondagem=sondagem,
            )
        except requests.RequestException as exc:
            ultima_causa = exc
            raise

    try:
        return executar_com_retry(
            _tentativa,
            metodo="GET",
            transitorios_extra=transitorios_extra,
            delays=_delays(),
            cancelar=_checador(prazo, cancelar),
            validar=_validar,
        )
    except OrcamentoEsgotado as exc:
        _verificar_cancelamento(cancelar)
        logger.warning(
            "Orçamento esgotado ao baixar %s; última causa: %s",
            url,
            _descrever_causa(ultima_causa or exc.__context__),
        )
        return None
    except HostIndisponivel as exc:
        _verificar_cancelamento(cancelar)
        logger.warning(
            "Falha de host ao baixar %s: circuito aberto para %s", url, exc
        )
        return None
    except requests.RequestException as exc:
        _verificar_cancelamento(cancelar)
        _registrar_falha_download(url, exc)
        return None
    except ConteudoInvalido as exc:
        _verificar_cancelamento(cancelar)
        logger.warning("Conteúdo inválido ao baixar %s: %s", url, exc)
        return None


def post_renovando_sessao(
    url_pagina: str,
    url_post: str,
    corpo: str,
    *,
    sessao: requests.Session | None = None,
    timeout: float = TIMEOUT,
    timeout_total: float | None = DOWNLOAD_TIMEOUT_S,
    prazo: _Prazo | None = None,
    validar: Callable[[requests.Response], bool] | None = None,
    inspectar_pagina: Callable[[requests.Response], bool] | None = None,
    transitorios_extra: frozenset[int] = frozenset(),
    headers: Mapping[str, str] | None = None,
    cancelar: Callable[[], None] | None = None,
    circuito: CircuitoHosts | None = None,
    sondagem: bool = False,
) -> requests.Response | None:
    """Resolve um documento do visualizador da CVM RAD com renovação de sessão.

    Faz o GET da página (origem do token/sessão) e o POST ``ExibirPDF``. A cada
    falha do POST, refaz o GET antes de repetir, tudo sob o orçamento do item.
    ``inspectar_pagina``, quando informado, valida cada página obtida; retornar
    ``False`` aborta a resolução (ex.: captcha habilitado). Retorna ``None`` em
    falha de rede, conteúdo inválido, cancelamento ou orçamento esgotado.
    """
    sessao = sessao or requests.Session()
    prazo = prazo or _Prazo(timeout_total)
    cabecalhos = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Requested-With": "XMLHttpRequest",
        **_cabecalhos(headers),
    }
    valida = validar or (lambda _resposta: True)
    ultima_causa: object = None

    def _validar(resposta: requests.Response) -> bool:
        nonlocal ultima_causa
        if valida(resposta):
            return True
        ultima_causa = "conteúdo inválido"
        return False

    def _renovar_pagina() -> None:
        pagina = _get(
            sessao,
            url_pagina,
            timeout,
            prazo,
            _cabecalhos(headers),
            cancelar=cancelar,
            circuito=circuito,
            sondagem=sondagem,
        )
        if inspectar_pagina is not None and not inspectar_pagina(pagina):
            raise PaginaRejeitada("página do visualizador rejeitada")

    def _post() -> requests.Response:
        _verificar_cancelamento(cancelar)
        if prazo.esgotado():
            raise OrcamentoEsgotado(_MOTIVO_ORCAMENTO)
        timeouts = _timeout_da_fase(prazo, timeout)
        resposta = _requisitar(
            lambda: sessao.post(
                url_post,
                data=corpo,
                timeout=timeouts,
                headers={**cabecalhos, "Referer": url_pagina},
            ),
            url_post,
            circuito,
            sondagem,
        )
        _verificar_cancelamento(cancelar)
        resposta.raise_for_status()
        _verificar_cancelamento(cancelar)
        return resposta

    def _tentativa() -> requests.Response:
        nonlocal ultima_causa
        try:
            _renovar_pagina()
            return _post()
        except requests.RequestException as exc:
            ultima_causa = exc
            raise

    try:
        return executar_com_retry(
            _tentativa,
            metodo="POST",
            repetivel=True,
            transitorios_extra=transitorios_extra,
            delays=_delays(),
            cancelar=_checador(prazo, cancelar),
            validar=_validar,
        )
    except PaginaRejeitada:
        _verificar_cancelamento(cancelar)
        logger.info("Página do visualizador da CVM rejeitada: %s", url_pagina)
        return None
    except OrcamentoEsgotado as exc:
        _verificar_cancelamento(cancelar)
        logger.warning(
            "Orçamento esgotado ao resolver PDF da CVM em %s; última causa: %s",
            url_post,
            _descrever_causa(ultima_causa or exc.__context__),
        )
        return None
    except HostIndisponivel as exc:
        _verificar_cancelamento(cancelar)
        logger.warning(
            "Falha de host ao resolver PDF da CVM em %s: circuito aberto para %s",
            url_post,
            exc,
        )
        return None
    except requests.RequestException as exc:
        _verificar_cancelamento(cancelar)
        _registrar_falha_cvm(url_post, exc)
        return None
    except ConteudoInvalido as exc:
        _verificar_cancelamento(cancelar)
        logger.warning("Conteúdo inválido da CVM em %s: %s", url_post, exc)
        return None


__all__ = [
    "CONNECT_TIMEOUT_S",
    "COOLDOWN_CIRCUITO_S",
    "DOWNLOAD_TIMEOUT_S",
    "ESPERA",
    "LIMITE_FALHAS_CIRCUITO",
    "TENTATIVAS",
    "TIMEOUT",
    "CircuitoHosts",
    "HostIndisponivel",
    "OrcamentoEsgotado",
    "PaginaRejeitada",
    "_Prazo",
    "baixar_conteudo",
    "chamar_com_opcoes",
    "post_renovando_sessao",
    "validar_html",
    "validar_pdf",
]
