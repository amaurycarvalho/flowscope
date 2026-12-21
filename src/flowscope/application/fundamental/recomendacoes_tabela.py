"""Resolução das recomendações exibidas nas colunas da tabela."""

from collections.abc import Mapping

from flowscope.application.fundamental.formatters import NA
from flowscope.application.fundamental_simplificado.apresentacao import (
    texto_recomendacao_simplificada,
)
from flowscope.domain.fundamental.models import (
    Filosofia,
    Recomendacao,
    ResultadoAvaliacao,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
    ResultadoFilosofiaSimplificado,
)


def _texto_recomendacao(valor: object) -> str:
    """Normaliza uma recomendação ou ausência para o texto da tabela."""
    if valor is None:
        return NA
    if isinstance(valor, ResultadoFilosofiaSimplificado):
        return texto_recomendacao_simplificada(valor)
    if isinstance(valor, Recomendacao):
        return valor.value
    texto = str(valor).strip()
    return texto or NA


def _recomendacao_mapping(objeto: Mapping, filosofia: Filosofia) -> str:
    """Extrai recomendação de um mapping com chaves da filosofia."""
    chaves = (
        ("graham", "Graham")
        if filosofia is Filosofia.GRAHAM
        else ("buffett", "Buffett")
    )
    for chave in chaves:
        if chave in objeto:
            valor = objeto[chave]
            if isinstance(valor, (AvaliacaoSimplificada, Mapping, tuple, list)):
                return _recomendacao_de_objeto(valor, filosofia)
            return _texto_recomendacao(valor)
    return NA


def _recomendacao_sequencia(objeto: tuple | list, filosofia: Filosofia) -> str:
    """Extrai recomendação de uma tupla/lista nos índices 0 e 1."""
    indice = 0 if filosofia is Filosofia.GRAHAM else 1
    if len(objeto) > indice:
        return _texto_recomendacao(objeto[indice])
    return NA


def _recomendacao_atributo(objeto: object, filosofia: Filosofia) -> str:
    """Extrai recomendação de atributo direto ou resultado interno."""
    atributo = "graham" if filosofia is Filosofia.GRAHAM else "buffett"
    if hasattr(objeto, atributo):
        return _texto_recomendacao(getattr(objeto, atributo))
    alvo = getattr(objeto, f"resultado_{atributo}", None)
    if isinstance(alvo, ResultadoFilosofiaSimplificado):
        return texto_recomendacao_simplificada(alvo)
    if alvo is not None and hasattr(alvo, "recomendacao"):
        return _texto_recomendacao(alvo.recomendacao)
    return NA


def _recomendacao_de_objeto(objeto: object, filosofia: Filosofia) -> str:
    """Extrai a recomendação de um resultado, mapping, tupla ou atributo."""
    if isinstance(objeto, AvaliacaoSimplificada):
        alvo = objeto.resultado_por_filosofia.get(filosofia)
        return texto_recomendacao_simplificada(alvo)
    if isinstance(objeto, ResultadoAvaliacao):
        return _texto_recomendacao(objeto.recomendacao(filosofia))
    if isinstance(objeto, Mapping):
        return _recomendacao_mapping(objeto, filosofia)
    if isinstance(objeto, (tuple, list)):
        return _recomendacao_sequencia(objeto, filosofia)
    return _recomendacao_atributo(objeto, filosofia)


def valores_recomendacoes(
    avaliacoes: Mapping[str, object] | object | None,
    ticker: str,
) -> tuple[str, str]:
    """Retorna os textos exibidos de Graham e Buffett para um ticker."""
    objeto: object | None = None
    if isinstance(avaliacoes, Mapping):
        objeto = avaliacoes.get(ticker)
    elif avaliacoes is not None:
        objeto = getattr(avaliacoes, ticker, avaliacoes)
    if objeto is None:
        return NA, NA
    return (
        _recomendacao_de_objeto(objeto, Filosofia.GRAHAM),
        _recomendacao_de_objeto(objeto, Filosofia.BUFFETT),
    )
