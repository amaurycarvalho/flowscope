"""Classificação econômica própria do perfil simplificado."""

from __future__ import annotations

import unicodedata

BANCO = "banco"
SEGURADORA = "seguradora"
NAO_FINANCEIRA = "nao_financeira"
CICLICA = "ciclica"
INTENSIVA_CAPITAL = "intensiva_capital"


def _normalizar(texto: str | None) -> str:
    """Remove acentos e normaliza o texto para comparação."""
    if not texto:
        return ""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(
        ch for ch in decomposto if not unicodedata.combining(ch)
    ).strip().lower()


def _contem(texto: str, termos: tuple[str, ...]) -> bool:
    """Indica se algum termo aparece no texto normalizado."""
    return any(termo in texto for termo in termos)


def classificar_economia_simplificada(
    setor: str | None,
    subsetor: str | None = None,
    explicita: str | None = None,
) -> str:
    """Classifica a natureza econômica sem depender do motor completo."""
    if explicita:
        normalizada = _normalizar(explicita).replace(" ", "_")
        if normalizada in (BANCO, SEGURADORA, CICLICA, INTENSIVA_CAPITAL):
            return normalizada
        if normalizada == NAO_FINANCEIRA:
            return normalizada
    texto = f"{_normalizar(setor)} {_normalizar(subsetor)}"
    if _contem(texto, ("banco", "bancos", "bancario")):
        return BANCO
    if _contem(texto, ("seguradora", "seguros", "previdencia", "resseguradora")):
        return SEGURADORA
    if _contem(texto, ("energia eletrica", "saneamento", "rodovias", "infraestrutura")):
        return INTENSIVA_CAPITAL
    if _contem(texto, ("mineracao", "siderurgia", "petroleo", "commodities")):
        return CICLICA
    return NAO_FINANCEIRA


__all__ = [
    "BANCO",
    "CICLICA",
    "INTENSIVA_CAPITAL",
    "NAO_FINANCEIRA",
    "SEGURADORA",
    "classificar_economia_simplificada",
]
