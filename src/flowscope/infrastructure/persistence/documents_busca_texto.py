"""Resolução de hits FTS e extração de trechos da busca textual."""
from __future__ import annotations

import logging
import unicodedata

from flowscope.application.chat.documentos import chave_curta_documento
from flowscope.application.noticias.fonte_chat import chave_curta
from flowscope.infrastructure.persistence.documents_repository_utils import (
    ESCOPO_NOTICIAS,
    PREFIXO_ESCOPO_DOCUMENTOS,
)

logger = logging.getLogger("flowscope")

def _resolver_hit(
    linha: dict[str, object], arvore: object | None
) -> dict[str, object] | None:
    """Devolve uma linha FTS convertida em resultado estruturado da árvore."""
    termos = [str(termo) for termo in linha.get("termos", ())]
    campo, trecho = _campo_e_trecho(linha, termos)
    if not campo:
        return None
    caminho = _caminho_arvore(linha, campo, arvore)
    if caminho is None:
        return None
    return {"caminho": caminho, "campo": campo, "trecho": trecho}


def _campo_e_trecho(
    linha: dict[str, object], termos: list[str]
) -> tuple[str, str]:
    """Seleciona o campo correspondente e o trecho limitado a 200 caracteres."""
    for campo in ("titulo", "resumo", "texto"):
        texto = str(linha.get(campo, "") or "")
        if not texto:
            continue
        trecho = _trecho_correspondente(texto, termos)
        if trecho is not None:
            return campo, trecho
    return "", ""


def _trecho_correspondente(
    texto: str, termos: list[str]
) -> str | None:
    """Extrai um trecho de até 200 caracteres ao redor de um termo."""
    dobrado, mapa = _dobrar_texto(texto)
    for termo in termos:
        alvo = _dobrar(termo)
        pos = dobrado.find(alvo)
        if pos < 0:
            continue
        inicio_original = mapa[pos] if pos < len(mapa) else 0
        fim_original = (
            mapa[min(pos + len(alvo), len(mapa) - 1)]
            if mapa
            else len(texto)
        )
        return _janela(texto, inicio_original, fim_original)
    return None


def _janela(texto: str, inicio: int, fim: int) -> str:
    """Recorta uma janela de até 200 caracteres sem marcação."""
    if len(texto) <= 200:
        return texto
    margem = max((200 - (fim - inicio)) // 2, 0)
    ini = max(inicio - margem, 0)
    fim_recorte = min(ini + 200, len(texto))
    ini = max(fim_recorte - 200, 0)
    return texto[ini:fim_recorte]


def _dobrar(texto: str) -> str:
    """Remove acentos e converte para minúsculas mantendo letras/dígitos."""
    normalizado = unicodedata.normalize("NFD", texto.lower())
    return "".join(ch for ch in normalizado if unicodedata.category(ch) != "Mn")


def _dobrar_texto(texto: str) -> tuple[str, list[int]]:
    """Dobra o texto mapeando cada caractere dobrado ao índice original."""
    partes: list[str] = []
    mapa: list[int] = []
    for indice, ch in enumerate(texto):
        base = ch.lower()
        sem_acento = "".join(
            c
            for c in unicodedata.normalize("NFD", base)
            if unicodedata.category(c) != "Mn"
        )
        for letra in sem_acento or base:
            partes.append(letra)
            mapa.append(indice)
    return "".join(partes), mapa


def _caminho_arvore(
    linha: dict[str, object], campo: str, arvore: object | None
) -> str | None:
    """Resolve o caminho canônico existente na árvore para o hit."""
    escopo = str(linha.get("escopo", ""))
    chave = str(linha.get("chave_estavel", ""))
    if escopo == ESCOPO_NOTICIAS:
        candidatos = _candidatos_noticia(linha, chave, campo)
    else:
        candidatos = _candidatos_documento(linha, chave, campo)
    for candidato in candidatos:
        if candidato is None:
            continue
        if arvore is None:
            return candidato
        try:
            if arvore.existe(candidato):  # type: ignore[attr-defined]
                return candidato
        except Exception:
            logger.warning("Falha ao validar hit na árvore", exc_info=True)
            continue
    return None


def _candidatos_noticia(
    linha: dict[str, object], chave: str, campo: str
) -> list[str | None]:
    """Gera os caminhos candidatos de uma notícia na árvore."""
    secao = linha.get("secao") or ""
    if not isinstance(secao, str) or not secao:
        return []
    base = f"/noticias/{secao}/{chave_curta(chave)}"
    folha = {"titulo": "titulo", "resumo": "resumo", "texto": "texto"}.get(campo)
    if campo == "titulo":
        return [f"{base}/titulo", base]
    if folha:
        return [f"{base}/{folha}", base]
    return [base]


def _candidatos_documento(
    linha: dict[str, object], chave: str, campo: str
) -> list[str | None]:
    """Gera os caminhos candidatos de um documento na árvore."""
    ticker = linha.get("ticker")
    if not isinstance(ticker, str) or not ticker:
        escopo = str(linha.get("escopo", ""))
        if escopo.startswith(PREFIXO_ESCOPO_DOCUMENTOS):
            ticker = escopo[len(PREFIXO_ESCOPO_DOCUMENTOS):]
    if not ticker:
        return []
    base = f"/documentos/{ticker}/{chave_curta_documento(chave)}"
    if campo == "titulo":
        return [base]
    if campo == "resumo":
        return [f"{base}/longo", f"{base}/curto", base]
    if campo == "texto":
        return [f"{base}/texto", base]
    return [base]


