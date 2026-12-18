"""Interpretação de números formatados em pt-BR para o filtro."""

import re
from decimal import Decimal, InvalidOperation

_SUFIXOS = {
    "%": Decimal(1),
    "x": Decimal(1),
    "d": Decimal(1),
    "mi": Decimal(10) ** 6,
    "bi": Decimal(10) ** 9,
}
_PADRAO_BR = re.compile(r"[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?")
_PADRAO_PONTO = re.compile(r"[+-]?\d+\.\d+")
_SUFIXO_RE = re.compile(r"\s*(mi|bi|%|x|d)\s*$", re.IGNORECASE)
_PREFIXO_MOEDA_RE = re.compile(r"^\s*R\$\s*", re.IGNORECASE)


def limpar_texto(valor: object) -> str:
    """Limpa espaços das extremidades e converte o valor em texto."""
    return "" if valor is None else str(valor).strip()


def interpretar_numero(texto: object) -> Decimal | None:
    """Interpreta um número formatado em pt-BR, ou ``None``."""
    bruto = _preparar_numero(texto)
    if not bruto:
        return None
    escala = Decimal(1)
    match = _SUFIXO_RE.search(bruto)
    if match:
        escala = _SUFIXOS[match.group(1).lower()]
        bruto = bruto[: match.start()].strip()
    normalizado = _normalizar_digitos(bruto)
    if normalizado is None:
        return None
    try:
        return Decimal(normalizado) * escala
    except InvalidOperation:
        return None


def _preparar_numero(texto: object) -> str | None:
    """Remove moeda, espaços e rejeita vazio ou ``N/A``."""
    if texto is None:
        return None
    bruto = str(texto).strip().replace("\u00a0", " ").replace("−", "-")
    if not bruto or bruto.casefold() == "n/a":
        return None
    bruto = _PREFIXO_MOEDA_RE.sub("", bruto).strip()
    return bruto or None


def _normalizar_digitos(bruto: str) -> str | None:
    """Normaliza separadores brasileiros/de ponto em literal decimal."""
    compacto = bruto.replace(" ", "")
    if "," in compacto:
        if not _PADRAO_BR.fullmatch(compacto):
            return None
        return compacto.replace(".", "").replace(",", ".")
    if _PADRAO_BR.fullmatch(compacto):
        return compacto.replace(".", "")
    if _PADRAO_PONTO.fullmatch(compacto):
        return compacto
    return None
