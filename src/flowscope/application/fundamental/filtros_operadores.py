"""Operadores e interpretação numérica do filtro de Fundamentos."""

import re

from flowscope.application.fundamental.filtros_numericos import (
    interpretar_numero,
    limpar_texto,
)

CONECTOR_E = "E"
CONECTOR_OU = "OU"
CONECTORES = (CONECTOR_E, CONECTOR_OU)

OP_IGUAL = "="
OP_DIFERENTE = "<>"
OP_MAIOR = ">"
OP_MENOR = "<"
OP_MAIOR_IGUAL = ">="
OP_MENOR_IGUAL = "<="
OP_CONTEM_TEXTO = "Contém Texto"
OP_NAO_CONTEM_TEXTO = "Não Contém Texto"
OP_INICIA_COM_TEXTO = "Inicia Com Texto"
OP_NAO_INICIA_COM_TEXTO = "Não Inicia Com Texto"
OP_CONTEM_LISTA = "Contém Lista"
OP_NAO_CONTEM_LISTA = "Não Contém Lista"
OP_REGEX = "RegEx"

OPERADORES = (
    OP_IGUAL,
    OP_DIFERENTE,
    OP_MAIOR,
    OP_MENOR,
    OP_MAIOR_IGUAL,
    OP_MENOR_IGUAL,
    OP_CONTEM_TEXTO,
    OP_NAO_CONTEM_TEXTO,
    OP_INICIA_COM_TEXTO,
    OP_NAO_INICIA_COM_TEXTO,
    OP_CONTEM_LISTA,
    OP_NAO_CONTEM_LISTA,
    OP_REGEX,
)

def avaliar_operador(
    texto_celula: object, operador: str, valor_regra: str
) -> bool:
    """Avalia um operador sobre o texto da célula e o valor da regra."""
    celula = "" if texto_celula is None else str(texto_celula)
    valor = limpar_texto(valor_regra)
    if operador in (OP_IGUAL, OP_DIFERENTE):
        return _comparar_igualdade(celula, valor, operador)
    if operador in (OP_MAIOR, OP_MENOR, OP_MAIOR_IGUAL, OP_MENOR_IGUAL):
        return _comparar_ordem(celula, valor, operador)
    if operador == OP_CONTEM_TEXTO:
        return valor.casefold() in celula.casefold()
    if operador == OP_NAO_CONTEM_TEXTO:
        return valor.casefold() not in celula.casefold()
    if operador in (OP_INICIA_COM_TEXTO, OP_NAO_INICIA_COM_TEXTO):
        return _comparar_inicio(
            celula, valor, operador == OP_INICIA_COM_TEXTO
        )
    if operador in (OP_CONTEM_LISTA, OP_NAO_CONTEM_LISTA):
        return _comparar_lista(celula, valor, operador == OP_CONTEM_LISTA)
    if operador == OP_REGEX:
        return _comparar_regex(celula, valor)
    return False


def _comparar_igualdade(celula: str, valor: str, operador: str) -> bool:
    """Compara numericamente ou como texto, sem mutar a célula."""
    numero_celula = interpretar_numero(celula)
    numero_valor = interpretar_numero(valor)
    if numero_celula is not None and numero_valor is not None:
        igual = numero_celula == numero_valor
        return igual if operador == OP_IGUAL else not igual
    if _eh_na(celula) and not _eh_na(valor):
        return False
    igual = _normalizar_texto(celula) == _normalizar_texto(valor)
    return igual if operador == OP_IGUAL else not igual


def _comparar_ordem(celula: str, valor: str, operador: str) -> bool:
    """Compara numericamente; texto ou ``N/A`` nunca satisfaz ordem."""
    numero_celula = interpretar_numero(celula)
    numero_valor = interpretar_numero(valor)
    if numero_celula is None or numero_valor is None:
        return False
    comparacoes = {
        OP_MAIOR: numero_celula > numero_valor,
        OP_MENOR: numero_celula < numero_valor,
        OP_MAIOR_IGUAL: numero_celula >= numero_valor,
        OP_MENOR_IGUAL: numero_celula <= numero_valor,
    }
    return comparacoes.get(operador, False)


def _comparar_inicio(celula: str, valor: str, inicia: bool) -> bool:
    """Compara o início do texto da célula sem diferenciar maiúsculas."""
    comeca = _normalizar_texto(celula).startswith(_normalizar_texto(valor))
    return comeca if inicia else not comeca


def _comparar_lista(celula: str, valor: str, contem: bool) -> bool:
    """Avalia itens separados por vírgula contra a célula."""
    itens = [
        item.strip().casefold() for item in valor.split(",") if item.strip()
    ]
    celula_norm = celula.casefold()
    encontrou = any(item in celula_norm for item in itens)
    return encontrou if contem else not encontrou


def _comparar_regex(celula: str, valor: str) -> bool:
    """Busca a expressão regular sem diferenciar maiúsculas."""
    try:
        return re.search(valor, celula, re.IGNORECASE) is not None
    except re.error:
        return False


def _eh_na(valor: str) -> bool:
    """Indica se o texto representa ausência de dado."""
    return _normalizar_texto(valor) == "n/a"


def _normalizar_texto(valor: str) -> str:
    """Normaliza texto para comparação sem diferenciar maiúsculas."""
    return valor.strip().casefold()
