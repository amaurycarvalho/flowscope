"""Derivação da árvore hierárquica do mapa mental."""

from __future__ import annotations

from dataclasses import dataclass, field

from flowscope.domain.mapa_mental.entities import (
    ROTULOS_GRUPO,
    ElementoMapa,
    GrupoMapa,
    MapaMental,
)
from flowscope.domain.mapa_mental.formato import tags_elemento
from flowscope.domain.mapa_mental.markdown import (
    renderizar_elemento_markdown,
    renderizar_grupo_markdown,
    renderizar_markdown,
)


@dataclass(frozen=True)
class NoMapa:
    """Nó derivado do mapa para exibição em árvores."""

    chave: str
    rotulo: str
    filhos: tuple[NoMapa, ...] = field(default_factory=tuple)
    tags: tuple[str, ...] = ()
    detalhe: str = ""


def _no_elemento(
    elemento: ElementoMapa, mapa: MapaMental
) -> NoMapa:
    """Retorna a folha do elemento com o Markdown de seus detalhes."""
    return NoMapa(
        chave=elemento.id,
        rotulo=elemento.titulo,
        tags=tags_elemento(elemento),
        detalhe=renderizar_elemento_markdown(elemento, mapa.relacoes),
    )


def _no_grupo(
    grupo: GrupoMapa,
    elementos: list[ElementoMapa],
    mapa: MapaMental,
) -> NoMapa:
    """Retorna o nó do grupo com os elementos folha abaixo."""
    return NoMapa(
        chave=grupo.value,
        rotulo=ROTULOS_GRUPO[grupo],
        filhos=tuple(_no_elemento(elemento, mapa) for elemento in elementos),
        detalhe=renderizar_grupo_markdown(grupo, elementos, mapa.relacoes),
    )


def derivar_arvore(mapa: MapaMental) -> NoMapa:
    """Retorna a árvore hierárquica do mapa com raiz no ticker."""
    grupos = [
        _no_grupo(
            grupo,
            [e for e in mapa.elementos if e.grupo is grupo],
            mapa,
        )
        for grupo in GrupoMapa.valores()
    ]
    return NoMapa(
        chave="ticker",
        rotulo=mapa.ticker,
        filhos=tuple(grupos),
        detalhe=renderizar_markdown(mapa),
    )
