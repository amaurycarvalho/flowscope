"""Recuperação lexical local indexada de evidências entre fontes."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from flowscope.application.mapa_mental.modelos import FonteColetada

_STOPWORDS = frozenset(
    {
        "a", "o", "e", "de", "da", "do", "das", "dos", "em", "no", "na",
        "para", "por", "com", "que", "sobre", "qual", "quais", "como", "uma",
        "um", "os", "as", "se", "ao", "à", "é",
    }
)
_TAMANHO_TRECHO = 300
_MAX_FRASES = 60


@dataclass(frozen=True)
class TrechoFonte:
    """Trecho relevante recuperado de uma fonte coletada."""

    id_fonte: str
    titulo: str
    trecho: str


@dataclass(frozen=True)
class _FraseIndexada:
    """Frase da fonte com tokens pré-calculados."""

    texto: str
    tokens: frozenset[str]


@dataclass(frozen=True)
class _FonteIndexada:
    """Fonte com tokens e frases pré-processados uma única vez."""

    fonte: FonteColetada
    tokens: frozenset[str]
    frases: tuple[_FraseIndexada, ...]


def _normalizar(texto: str) -> str:
    """Normaliza texto para comparação lexical sem acentos."""
    base = unicodedata.normalize("NFKD", texto or "")
    ascii_text = base.encode("ascii", "ignore").decode("ascii").lower()
    return ascii_text


def _tokens(texto: str) -> frozenset[str]:
    """Retorna tokens alfabéticos úteis, removendo palavras vazias."""
    return frozenset(
        token
        for token in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if len(token) >= 3 and token not in _STOPWORDS
    )


def _frases(conteudo: str) -> tuple[_FraseIndexada, ...]:
    """Pré-processa as frases da fonte em uma única passagem."""
    partes = [
        parte.strip()
        for parte in re.split(r"(?<=[.!?;])\s+|\n+", conteudo)
        if parte.strip()
    ]
    return tuple(
        _FraseIndexada(texto=parte, tokens=_tokens(parte))
        for parte in partes[:_MAX_FRASES]
    )


class IndiceLexical:
    """Índice lexical reutilizável pelas consultas de evidências."""

    def __init__(self: IndiceLexical, fontes: Sequence[FonteColetada]) -> None:
        """Indexa tokens das fontes e das suas frases uma única vez."""
        self._fontes = tuple(
            _FonteIndexada(
                fonte=fonte,
                tokens=_tokens(fonte.titulo + "\n" + fonte.conteudo),
                frases=_frases(fonte.conteudo),
            )
            for fonte in fontes
        )

    def recuperar(
        self: IndiceLexical,
        pergunta: str,
        *,
        excluir_chave: str | None = None,
        maximo: int = 4,
    ) -> list[TrechoFonte]:
        """Retorna trechos das fontes mais aderentes à pergunta."""
        tokens = _tokens(pergunta)
        if not tokens or maximo <= 0:
            return []
        candidatos = [
            (len(tokens & entrada.tokens), entrada.fonte.chave, entrada)
            for entrada in self._fontes
            if entrada.fonte.chave != excluir_chave
        ]
        candidatos = [item for item in candidatos if item[0] > 0]
        candidatos.sort(key=lambda item: (-item[0], item[1]))
        return [
            TrechoFonte(
                id_fonte=entrada.fonte.chave,
                titulo=entrada.fonte.titulo,
                trecho=_melhor_trecho(entrada, tokens),
            )
            for _, _, entrada in candidatos[:maximo]
        ]


def _melhor_trecho(
    entrada: _FonteIndexada, tokens: frozenset[str]
) -> str:
    """Seleciona a frase da fonte com maior interseção de tokens."""
    melhores: list[tuple[int, int, str]] = []
    for indice, frase in enumerate(entrada.frases):
        pontuacao = len(tokens & frase.tokens)
        if pontuacao:
            melhores.append((pontuacao, -indice, frase.texto))
    if not melhores:
        return " ".join(entrada.fonte.conteudo.split())[:_TAMANHO_TRECHO]
    melhores.sort(reverse=True)
    return " ".join(melhores[0][2].split())[:_TAMANHO_TRECHO]


def recuperar_evidencias(
    pergunta: str,
    fontes: Sequence[FonteColetada],
    *,
    excluir_chave: str | None = None,
    maximo: int = 4,
) -> list[TrechoFonte]:
    """Retorna trechos das fontes mais aderentes à pergunta."""
    indice = IndiceLexical(fontes)
    return indice.recuperar(
        pergunta, excluir_chave=excluir_chave, maximo=maximo
    )
