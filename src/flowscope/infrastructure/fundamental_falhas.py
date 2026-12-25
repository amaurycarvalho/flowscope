"""Classificação de exceções de infraestrutura em categorias neutras.

A aplicação não importa ``requests`` nem os erros tipados de cada fonte; esta
camada traduz falhas concretas para :class:`CategoriaFalha`.
"""

from __future__ import annotations

import requests

from flowscope.application.fundamental_aquisicao import CategoriaFalha
from flowscope.domain.fii.errors import TickerNaoEncontrado
from flowscope.infrastructure.download_resiliente import HostIndisponivel
from flowscope.infrastructure.fii.fundamentus.errors import (
    LayoutChanged,
    NetworkError,
)

_STATUS_CONEXAO = frozenset({408, 429})


def classificar_falha_excecao(exc: BaseException) -> CategoriaFalha:
    """Traduz uma exceção concreta para a categoria neutra correspondente."""
    if isinstance(exc, TickerNaoEncontrado):
        return CategoriaFalha.TICKER_INEXISTENTE
    if isinstance(exc, LayoutChanged):
        return CategoriaFalha.LAYOUT
    if isinstance(exc, NetworkError):
        return CategoriaFalha.CONEXAO
    if isinstance(exc, HostIndisponivel):
        return CategoriaFalha.CONEXAO
    if isinstance(exc, requests.HTTPError):
        return _categoria_http(exc)
    if isinstance(
        exc,
        (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
            TimeoutError,
            ConnectionError,
        ),
    ):
        return CategoriaFalha.CONEXAO
    return CategoriaFalha.OUTRA


def _categoria_http(exc: requests.HTTPError) -> CategoriaFalha:
    """Classifica um erro HTTP: 429 e 5xx indicam indisponibilidade."""
    resposta = getattr(exc, "response", None)
    status = getattr(resposta, "status_code", None)
    if status is None:
        return CategoriaFalha.OUTRA
    if status in _STATUS_CONEXAO or 500 <= int(status) < 600:
        return CategoriaFalha.CONEXAO
    return CategoriaFalha.OUTRA


__all__ = ["classificar_falha_excecao"]
