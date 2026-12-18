"""Validação e normalização estrutural do mapa mental."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import replace

from flowscope.domain.mapa_mental.entities import (
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
    RelacaoMapa,
    UnidadeInvestigacao,
)

SCHEMA_VERSION_MAPA = 1
_NAO_ALNUM = re.compile(r"[^a-z0-9]+")
_VAZIOS = frozenset({"", "-", "n/a", "na", "none", "null"})


def normalizar_id(texto: str) -> str:
    """Retorna um identificador estável e determinístico em formato slug."""
    base = unicodedata.normalize("NFKD", texto or "")
    ascii_text = base.encode("ascii", "ignore").decode("ascii").lower()
    slug = _NAO_ALNUM.sub("-", ascii_text).strip("-")
    return slug or "item"


def _filtro_fontes(
    evidencias: Iterable[Evidencia], fontes_validas: set[str] | None
) -> tuple[Evidencia, ...]:
    """Retorna apenas evidências com fonte identificável e válida."""
    resultado: list[Evidencia] = []
    for evidencia in evidencias:
        if not isinstance(evidencia, Evidencia):
            continue
        if not str(evidencia.id_fonte or "").strip():
            continue
        if fontes_validas is not None and evidencia.id_fonte not in fontes_validas:
            continue
        resultado.append(evidencia)
    return tuple(resultado)


def _normalizar_elemento(
    elemento: ElementoMapa, fontes_validas: set[str] | None
) -> ElementoMapa | None:
    """Retorna o elemento normalizado, ou ``None`` quando inválido."""
    if not isinstance(elemento, ElementoMapa):
        return None
    if not isinstance(elemento.grupo, GrupoMapa):
        return None
    if not str(elemento.id or "").strip():
        return None
    if not str(elemento.titulo or "").strip():
        return None
    evidencias = _filtro_fontes(elemento.evidencias, fontes_validas)
    if not evidencias:
        return None
    confianca = min(max(float(elemento.confianca), 0.0), 1.0)
    return replace(
        elemento,
        id=normalizar_id(elemento.id),
        titulo=" ".join(elemento.titulo.split()),
        texto=" ".join(elemento.texto.split()),
        confianca=confianca,
        evidencias=evidencias,
    )


def _elementos_validos(
    mapa: MapaMental, fontes_validas: set[str] | None
) -> tuple[ElementoMapa, ...]:
    """Filtra, deduplica e ordena os elementos do mapa."""
    vistos: set[str] = set()
    por_id: dict[str, ElementoMapa] = {}
    for elemento in mapa.elementos:
        normalizado = _normalizar_elemento(elemento, fontes_validas)
        if normalizado is None or normalizado.id in vistos:
            continue
        vistos.add(normalizado.id)
        por_id[normalizado.id] = normalizado
    ordem = {grupo: indice for indice, grupo in enumerate(GrupoMapa.valores())}
    return tuple(
        sorted(por_id.values(), key=lambda item: (ordem[item.grupo], item.id))
    )


def _relacao_valida(
    relacao: RelacaoMapa,
    ids_elementos: set[str],
    fontes_validas: set[str] | None,
) -> RelacaoMapa | None:
    """Retorna a relação normalizada, ou ``None`` quando inválida."""
    if not isinstance(relacao, RelacaoMapa):
        return None
    if relacao.origem_id not in ids_elementos:
        return None
    if relacao.destino_id not in ids_elementos:
        return None
    evidencias = _filtro_fontes(relacao.evidencias, fontes_validas)
    if not evidencias:
        return None
    rid = normalizar_id(relacao.id or f"{relacao.origem_id}-{relacao.destino_id}")
    return replace(relacao, id=rid, evidencias=evidencias)


def _relacoes_validas(
    relacoes: Iterable[RelacaoMapa],
    ids_elementos: set[str],
    fontes_validas: set[str] | None,
) -> tuple[RelacaoMapa, ...]:
    """Retorna relações com origem/destino existentes e evidência rastreável."""
    vistos: set[str] = set()
    resultado: list[RelacaoMapa] = []
    for relacao in relacoes:
        normalizada = _relacao_valida(relacao, ids_elementos, fontes_validas)
        if normalizada is None or normalizada.id in vistos:
            continue
        vistos.add(normalizada.id)
        resultado.append(normalizada)
    return tuple(sorted(resultado, key=lambda item: item.id))


def _questoes_validas(questoes: Iterable[str]) -> tuple[str, ...]:
    """Retorna questões limpas, sem duplicatas e preservando a ordem."""
    vistas: set[str] = set()
    resultado: list[str] = []
    for questao in questoes:
        limpa = " ".join(str(questao or "").split())
        if not limpa or limpa.lower() in _VAZIOS or limpa in vistas:
            continue
        vistas.add(limpa)
        resultado.append(limpa)
    return tuple(resultado)


def _investigacao_valida(
    unidades: Iterable[UnidadeInvestigacao],
    fontes_validas: set[str] | None,
) -> tuple[UnidadeInvestigacao, ...]:
    """Retorna unidades de investigação com perguntas e evidências válidas."""
    resultado: list[UnidadeInvestigacao] = []
    for unidade in unidades:
        if not isinstance(unidade, UnidadeInvestigacao):
            continue
        if not str(unidade.pergunta or "").strip():
            continue
        evidencias = _filtro_fontes(unidade.evidencias, fontes_validas)
        resultado.append(replace(unidade, evidencias=evidencias))
    return tuple(resultado)


def validar_mapa(
    mapa: MapaMental, fontes_validas: set[str] | None = None
) -> MapaMental:
    """Valida e normaliza o mapa, descartando itens sem origem rastreável."""
    elementos = _elementos_validos(mapa, fontes_validas)
    ids = {elemento.id for elemento in elementos}
    relacoes = _relacoes_validas(mapa.relacoes, ids, fontes_validas)
    return replace(
        mapa,
        ticker=mapa.ticker.strip().upper(),
        schema_version=SCHEMA_VERSION_MAPA,
        elementos=elementos,
        relacoes=relacoes,
        questoes_abertas=_questoes_validas(mapa.questoes_abertas),
        investigacao=_investigacao_valida(mapa.investigacao, fontes_validas),
    )
