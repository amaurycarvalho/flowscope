"""Validação e casamento de consultas de busca nas árvores de conteúdo.

A consulta sem expressão regular exige ao menos três caracteres contando
espaços e compara sem diferenciar maiúsculas/minúsculas. A consulta com
expressão regular mantém o case, valida a sintaxe e reutiliza a proteção
contra padrões catastróficos e timeout do módulo de segurança de regex.
"""

from flowscope.application.chat.seguranca_regex import (
    BuscaRegex,
    PadraoBloqueado,
    PadraoInvalido,
    TimeoutRegex,
)

__all__ = [
    "BuscaInvalida",
    "ConsultaBusca",
    "TempoBuscaExcedido",
    "validar_consulta",
]

_MENSAGEM_VAZIA = "Digite um texto para buscar."
_MENSAGEM_CURTA = "Informe ao menos 3 caracteres para buscar."
_MENSAGEM_REGEX_INVALIDA = "Expressão regular inválida."
_MENSAGEM_REGEX_INSEGURA = "Expressão regular inválida ou insegura."
_MENSAGEM_TIMEOUT = "A busca excedeu o tempo limite."


class BuscaInvalida(ValueError):
    """Consulta rejeitada na validação, com mensagem exibível ao usuário."""


class TempoBuscaExcedido(Exception):
    """Casamento de regex abortado por exceder o tempo limite."""


class ConsultaBusca:
    """Consulta validada, pronta para casar textos na thread de trabalho."""

    def __init__(
        self: "ConsultaBusca",
        texto: str,
        *,
        expressao: BuscaRegex | None = None,
    ) -> None:
        """Guarda o texto literal ou a expressão regular já compilada."""
        self._texto = texto
        self._expressao = expressao

    @property
    def regex(self: "ConsultaBusca") -> bool:
        """Indica se a consulta usa expressão regular."""
        return self._expressao is not None

    def corresponde(self: "ConsultaBusca", texto: str) -> bool:
        """Indica se o texto casa com a consulta."""
        if self._expressao is None:
            return self._texto.casefold() in texto.casefold()
        try:
            return self._expressao.buscar(texto)
        except TimeoutRegex as exc:
            raise TempoBuscaExcedido(_MENSAGEM_TIMEOUT) from exc


def validar_consulta(texto: str, regex: bool) -> ConsultaBusca:
    """Valida a consulta e devolve a representação pronta para o casamento."""
    if not texto:
        raise BuscaInvalida(_MENSAGEM_VAZIA)
    if not regex:
        if len(texto) < 3:
            raise BuscaInvalida(_MENSAGEM_CURTA)
        return ConsultaBusca(texto)
    try:
        expressao = BuscaRegex(texto)
    except PadraoBloqueado as exc:
        raise BuscaInvalida(_MENSAGEM_REGEX_INSEGURA) from exc
    except PadraoInvalido as exc:
        raise BuscaInvalida(_MENSAGEM_REGEX_INVALIDA) from exc
    return ConsultaBusca(texto, expressao=expressao)
