"""Reconhecimento de datas e valores por BDR em avisos aos acionistas."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from flowscope.infrastructure.b3.bdr.parser_datas import (
    _DATA_COM,
    _DATA_PAGAMENTO,
    _NUMERO,
    _datas,
)

_VALOR_POR_BDR = re.compile(
    rf"R\$\s*({_NUMERO})\s*(?:por|/|per|for\s+each|cada)\s*"
    r"(?:BDR|BDRs)\b",
    re.IGNORECASE,
)


def _valores(texto: str) -> list[tuple[int, int, Decimal]]:
    """Coleta valores por BDR reconhecíveis, em ordem de posição."""
    resultado: list[tuple[int, int, Decimal]] = []
    for match in _VALOR_POR_BDR.finditer(texto):
        valor = _decimal_valor(match.group(1))
        if valor is not None:
            resultado.append((match.start(), match.end(), valor))
    return resultado


def _decimal_valor(texto: str) -> Decimal | None:
    """Interpreta número com vírgula/ponto decimal."""
    bruto = texto.strip()
    if "," in bruto:
        normalizado = bruto.replace(".", "").replace(",", ".")
    else:
        normalizado = bruto
    try:
        return Decimal(normalizado)
    except InvalidOperation:
        return None


def pares_eventos(
    texto: str,
) -> list[tuple[Decimal | None, date | None, str]]:
    """Pareia valores e datas-com em eventos, preservando a ordem do texto."""
    valores = _valores(texto)
    datas = _datas(_DATA_COM, texto)
    if not valores:
        return []
    pares, usados = _pares_principais(texto, valores, datas)
    pares = _completar_pares(datas, usados, pares)
    return [
        (valor, data, trecho)
        for _inicio, valor, data, trecho in pares
    ]


def _pares_principais(
    texto: str,
    valores: list[tuple[int, int, Decimal]],
    datas: list[tuple[int, int, date]],
) -> tuple[list[tuple[int, Decimal, date | None, str]], set[int]]:
    """Pareia cada valor com a data-com do seu trecho."""
    usados: set[int] = set()
    pares: list[tuple[int, Decimal, date | None, str]] = []
    for indice, (inicio, fim, valor) in enumerate(valores):
        proximo = valores[indice + 1][0] if indice + 1 < len(valores) else len(texto)
        anterior = valores[indice - 1][1] if indice > 0 else 0
        data = _escolher_data(datas, usados, anterior, inicio, fim, proximo)
        pares.append((inicio, valor, data, texto[anterior:proximo]))
    return pares, usados


def _completar_pares(
    datas: list[tuple[int, int, date]],
    usados: set[int],
    pares: list[tuple[int, Decimal, date | None, str]],
) -> list[tuple[int, Decimal, date | None, str]]:
    """Pareia valores e datas restantes preservando a ordem."""
    datas_livres = [item for pos, item in enumerate(datas) if pos not in usados]
    valores_livres = [
        pos
        for pos, (_inicio, _valor, data, _trecho) in enumerate(pares)
        if data is None
    ]
    for pos_valor, data in zip(valores_livres, datas_livres):
        inicio, valor, _data, trecho = pares[pos_valor]
        pares[pos_valor] = (inicio, valor, data[2], trecho)
    return pares


def _escolher_data(
    datas: list[tuple[int, int, date]],
    usados: set[int],
    anterior: int,
    inicio: int,
    fim: int,
    proximo: int,
) -> date | None:
    """Escolhe a data-com mais próxima dentro do trecho do evento."""
    candidatas = [
        (pos, item)
        for pos, item in enumerate(datas)
        if pos not in usados and anterior <= item[0] < proximo
    ]
    if not candidatas:
        return None
    depois = [item for item in candidatas if item[1][0] >= fim]
    escolhidas = depois or candidatas
    pos, (_inicio_data, _fim_data, data) = min(
        escolhidas, key=lambda par: _distancia(par[1], inicio, fim)
    )
    usados.add(pos)
    return data


def _distancia(
    item: tuple[int, int, date], inicio: int, fim: int
) -> int:
    """Distância entre a posição da data e o intervalo do valor."""
    inicio_data, fim_data, _data = item
    if fim <= inicio_data:
        return inicio_data - fim
    if fim_data <= inicio:
        return inicio - fim_data
    return 0


def data_pagamento_do_evento(trecho: str, plano: str) -> date | None:
    """Retorna a data de pagamento do trecho do evento ou do aviso."""
    datas = _datas(_DATA_PAGAMENTO, trecho)
    if datas:
        return datas[0][2]
    datas = _datas(_DATA_PAGAMENTO, plano)
    return datas[0][2] if datas else None


