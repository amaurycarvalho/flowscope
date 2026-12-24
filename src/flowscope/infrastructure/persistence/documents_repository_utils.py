"""Utilitários de escopo, caminho e consulta do domínio documentos/notícias."""
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import PurePosixPath

from flowscope.application.busca_textual_port import (
    MOTIVO_CONSULTA_INVALIDA,
    BuscaTextualError,
)
from flowscope.domain.fii.guidance import (
    METODO_IA,
    AvaliacaoGuidance,
    Guidance,
)
from flowscope.infrastructure.persistence.errors import PersistenceValidationError

#: Escopo global das notícias.
ESCOPO_NOTICIAS = "noticias"

#: Prefixo de escopo dos documentos por ticker.
PREFIXO_ESCOPO_DOCUMENTOS = "documentos:"

#: Limite máximo de caracteres de uma consulta lexical.
LIMITE_CONSULTA = 500

#: Limite máximo de resultados por página lexical.
LIMITE_RESULTADOS = 20

#: Tamanho máximo do trecho retornado.
TAMANHO_TRECHO = 200

_TERMO_LEXICAL = re.compile(r"[^\W_]+", re.UNICODE)


def escopo_documentos(ticker: str) -> str:
    """Deriva o escopo canônico de documentos de um ticker."""
    return f"{PREFIXO_ESCOPO_DOCUMENTOS}{ticker.strip().upper()}"


def escopo_para_ticker(ticker: str) -> str:
    """Traduz o argumento de store (ticker ou ``NOTICIAS``) para o escopo."""
    normalizado = (ticker or "").strip().upper()
    if normalizado == "NOTICIAS":
        return ESCOPO_NOTICIAS
    return escopo_documentos(normalizado)


def validar_caminho_relativo(chave: str) -> str:
    """Valida e normaliza uma chave relativa, rejeitando traversal/absoluto."""
    if not isinstance(chave, str):
        raise PersistenceValidationError("Chave de documento deve ser texto")
    texto = chave.strip()
    if not texto or "\x00" in texto or "\\" in texto:
        raise PersistenceValidationError(
            f"Caminho relativo inválido para documento: {chave!r}"
        )
    caminho = PurePosixPath(texto)
    if caminho.is_absolute() or caminho.anchor:
        raise PersistenceValidationError(
            f"Caminho absoluto não é permitido: {chave!r}"
        )
    partes = caminho.parts
    if not partes or any(parte in ("", ".", "..") for parte in partes):
        raise PersistenceValidationError(
            f"Caminho com traversal não é permitido: {chave!r}"
        )
    return caminho.as_posix()


def normalizar_consulta(consulta: str) -> tuple[str, list[str]]:
    """Sanitiza a consulta e devolve o ``MATCH`` parametrizado e os termos."""
    if not isinstance(consulta, str):
        raise BuscaTextualError(
            MOTIVO_CONSULTA_INVALIDA,
            "consulta",
            "informe uma consulta textual",
        )
    texto = consulta.strip()
    if not texto:
        raise BuscaTextualError(
            MOTIVO_CONSULTA_INVALIDA,
            "consulta vazia",
            "informe ao menos um termo para a busca textual",
        )
    if len(texto) > LIMITE_CONSULTA:
        raise BuscaTextualError(
            MOTIVO_CONSULTA_INVALIDA,
            f"consulta excede {LIMITE_CONSULTA} caracteres",
            "reduza a consulta a no máximo 500 caracteres",
        )
    termos = _TERMO_LEXICAL.findall(texto)
    if not termos:
        raise BuscaTextualError(
            MOTIVO_CONSULTA_INVALIDA,
            "consulta sem termo válido",
            "use palavras ou números (ex.: PETR4)",
        )
    expressao = " ".join('"' + termo.replace('"', '""') + '"' for termo in termos)
    return expressao, termos


def _ticker_de_escopo(escopo: str) -> str:
    """Traduz o escopo persistido para o argumento de ticker do store."""
    if escopo == ESCOPO_NOTICIAS:
        return "NOTICIAS"
    if escopo.startswith(PREFIXO_ESCOPO_DOCUMENTOS):
        return escopo[len(PREFIXO_ESCOPO_DOCUMENTOS):]
    return escopo.upper()


def _tipo_de_escopo(escopo: str) -> str:
    """Deriva o tipo do documento a partir do escopo."""
    return "noticia" if escopo == ESCOPO_NOTICIAS else "documento"


def _metadados_derivados(
    escopo: str, chave: str, ticker: str | None
) -> dict[str, object]:
    """Deriva ticker, ano, mês e tipo de arquivo do escopo e do caminho."""
    ticker_derivado = ticker
    if ticker_derivado is None and escopo.startswith(PREFIXO_ESCOPO_DOCUMENTOS):
        ticker_derivado = escopo[len(PREFIXO_ESCOPO_DOCUMENTOS):]
    if escopo == ESCOPO_NOTICIAS:
        ano, mes = _ano_mes_caminho(chave)
    else:
        ano, mes = _ano_mes_caminho(chave)
    sufixo = PurePosixPath(chave).suffix.lstrip(".").lower() or None
    return {
        "ticker": ticker_derivado.upper() if ticker_derivado else None,
        "ano": ano,
        "mes": mes,
        "tipo_arquivo": sufixo,
    }


def _ano_mes_caminho(chave: str) -> tuple[int | None, int | None]:
    """Extrai ``(ano, mês)`` do primeiro par numérico ``AAAA/MM`` do caminho."""
    partes = PurePosixPath(chave).parts
    for indice, parte in enumerate(partes):
        if not (parte.isdigit() and len(parte) == 4):
            continue
        if indice + 1 < len(partes) and partes[indice + 1].isdigit():
            mes = int(partes[indice + 1])
            if 1 <= mes <= 12:
                return int(parte), mes
    return None, None


def _relativo_possivel(valor: str) -> str | None:
    """Normaliza um caminho relativo candidato, ou ``None`` se inválido."""
    texto = (valor or "").strip()
    if not texto or texto.startswith("/") or "\\" in texto:
        return None
    try:
        return validar_caminho_relativo(texto)
    except PersistenceValidationError:
        return None


def _corrente_guidance(
    entradas: Mapping[str, AvaliacaoGuidance]
) -> Guidance | None:
    """Deriva o guidance corrente com desempate por método e avaliação."""
    com_guidance = [
        avaliacao for avaliacao in entradas.values() if avaliacao.guidance is not None
    ]
    if not com_guidance:
        return None
    mais_recente = max(
        com_guidance,
        key=lambda avaliacao: (
            avaliacao.data_relatorio,
            1 if avaliacao.metodo == METODO_IA else 0,
            _momento(avaliacao.avaliado_em),
        ),
    )
    return mais_recente.guidance


def _momento(valor: object) -> datetime:
    """Normaliza o momento da avaliação para comparação, com piso estável."""
    if not isinstance(valor, datetime):
        return datetime.min.replace(tzinfo=UTC)
    if valor.tzinfo is None:
        return valor.replace(tzinfo=UTC)
    return valor.astimezone(UTC)


__all__ = [
    "ESCOPO_NOTICIAS",
    "LIMITE_CONSULTA",
    "LIMITE_RESULTADOS",
    "PREFIXO_ESCOPO_DOCUMENTOS",
    "TAMANHO_TRECHO",
    "escopo_documentos",
    "escopo_para_ticker",
    "normalizar_consulta",
    "validar_caminho_relativo",
]
