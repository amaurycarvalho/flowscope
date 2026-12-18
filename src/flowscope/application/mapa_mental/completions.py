"""Helpers de chamada à LLM e detecção de modelo/cancelamento."""

from __future__ import annotations

from collections.abc import Callable

from flowscope.application.mapa_mental.prompts import PROMPT_CORRECAO_JSON
from flowscope.domain.llm import LLMPort


def modelo_de(llm: LLMPort | None) -> str:
    """Retorna o modelo exposto pelo adaptador de IA ou ``desconhecido``."""
    if llm is None:
        return "desconhecido"
    for atributo in ("modelo", "model"):
        valor = getattr(llm, atributo, None)
        if isinstance(valor, str) and valor.strip():
            return valor
    return "desconhecido"


def cancelado(token: object | None) -> bool:
    """Indica se o token de cancelamento foi acionado."""
    return bool(getattr(token, "is_set", False))


def chamar_com_correcao(
    llm: LLMPort,
    system_prompt: str,
    mensagem: str,
    parser: Callable[[str], object | None],
) -> object | None:
    """Chama a LLM e tenta uma correção quando o parser rejeita a resposta."""
    mensagens = [{"role": "user", "content": mensagem}]
    for tentativa in range(2):
        resposta = llm.complete(mensagens, system_prompt=system_prompt)
        interpretado = parser(resposta.texto)
        if interpretado is not None:
            return interpretado
        if tentativa == 0:
            mensagens.append({"role": "assistant", "content": resposta.texto})
            mensagens.append({"role": "user", "content": PROMPT_CORRECAO_JSON})
    return None
