"""Helpers comuns de normalização, hash e conteúdo de fontes do mapa."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

LIMITE_HASH_TEXTO = 40000


def normalizar_texto(texto: str | None) -> str:
    """Retorna texto com espaços de linha normalizados."""
    if not texto:
        return ""
    return "\n".join(linha.strip() for linha in texto.splitlines()).strip()


def hash_fonte(partes: Iterable[str]) -> str:
    """Retorna hash SHA-256 determinístico do conteúdo disponível."""
    digest = hashlib.sha256()
    for parte in partes:
        texto = normalizar_texto(parte)[:LIMITE_HASH_TEXTO]
        if not texto:
            continue
        digest.update(texto.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


def conteudo_fonte(partes: Iterable[str], limite: int) -> str:
    """Retorna o conteúdo analisável priorizando as partes fornecidas."""
    textos = [texto for texto in (normalizar_texto(p) for p in partes) if texto]
    return "\n\n".join(textos)[:limite]


def conteudo_prioritario(
    partes: Iterable[str | None], limite: int,
    *,
    prefixo: str = "",
) -> str:
    """Retorna o primeiro conteúdo disponível, truncado no limite."""
    for parte in partes:
        texto = normalizar_texto(parte)
        if texto:
            base = f"{prefixo}\n{texto}" if prefixo else texto
            return base[:limite]
    return (normalizar_texto(prefixo))[:limite] if prefixo else ""
