"""Utilidades base de extração e normalização JSON dos analistas."""

from __future__ import annotations

import json
import re

from flowscope.domain.mapa_mental import Evidencia

_CERCA = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extrair_json(texto: str) -> object | None:
    """Retorna o objeto JSON extraído de texto cru, bloco cercado ou chaves."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    candidatos = [texto.strip()]
    cercado = _CERCA.search(texto)
    if cercado is not None:
        candidatos.append(cercado.group(1).strip())
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio >= 0 and fim > inicio:
        candidatos.append(texto[inicio : fim + 1])
    for candidato in candidatos:
        try:
            valor = json.loads(candidato)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(valor, dict):
            return valor
    return None


def _pular_separadores(texto: str, posicao: int) -> int:
    """Avança sobre espaços e vírgulas de uma lista JSON."""
    while posicao < len(texto) and texto[posicao] in " \t\r\n,":
        posicao += 1
    return posicao


def _decodificar_objeto(
    texto: str, posicao: int, decodificador: json.JSONDecoder
) -> tuple[dict | None, int]:
    """Decodifica um objeto JSON completo na posição, ou retorna ``None``."""
    try:
        item, novo = decodificador.raw_decode(texto, posicao)
    except (json.JSONDecodeError, ValueError):
        return None, posicao
    return (item, novo) if isinstance(item, dict) else (None, posicao)


def _decodificar_lista(
    texto: str, inicio: int, decodificador: json.JSONDecoder
) -> list[dict]:
    """Decodifica objetos completos até o fim ou o corte da lista."""
    resultado: list[dict] = []
    posicao = inicio + 1
    while posicao < len(texto):
        posicao = _pular_separadores(texto, posicao)
        if posicao >= len(texto) or texto[posicao] == "]":
            break
        item, posicao = _decodificar_objeto(texto, posicao, decodificador)
        if item is None:
            break
        resultado.append(item)
    return resultado


def extrair_lista_parcial(texto: str, chave: str) -> list[dict]:
    """Extrai objetos completos de uma lista JSON truncada."""
    if not isinstance(texto, str) or not chave:
        return []
    marcador = texto.find(f'"{chave}"')
    if marcador < 0:
        return []
    inicio = texto.find("[", marcador)
    if inicio < 0:
        return []
    return _decodificar_lista(texto, inicio, json.JSONDecoder())


def _texto(valor: object) -> str:
    """Retorna valor em texto limpo, com vazio para não strings."""
    return " ".join(valor.split()) if isinstance(valor, str) else ""


def _texto_longo(valor: object) -> str:
    """Retorna texto com parágrafos preservados e extremos limpos."""
    return valor.strip() if isinstance(valor, str) else ""


def _lista(valor: object) -> list:
    """Retorna a lista informada ou lista vazia."""
    return valor if isinstance(valor, list) else []


def _enum(valor: object, classe: type, padrao: object) -> object:
    """Retorna o enum do texto, caindo no padrão quando inválido."""
    try:
        return classe(str(valor).strip().lower())
    except (ValueError, TypeError):
        return padrao


def _evidencias(
    valor: object, fontes_validas: set[str] | None
) -> tuple[Evidencia, ...]:
    """Retorna evidências válidas, exigindo id_fonte conhecido."""
    resultado: list[Evidencia] = []
    for item in _lista(valor):
        if not isinstance(item, dict):
            continue
        id_fonte = _texto(item.get("id_fonte"))
        if not id_fonte:
            continue
        if fontes_validas is not None and id_fonte not in fontes_validas:
            continue
        resultado.append(
            Evidencia(
                id_fonte=id_fonte,
                tipo_fonte=_texto(item.get("tipo_fonte")) or "documento",
                titulo=_texto(item.get("titulo")),
                caminho_ou_url=_texto(item.get("caminho_ou_url")),
                data=_texto(item.get("data")),
                trecho=_texto(item.get("trecho")),
            )
        )
    return tuple(resultado)
