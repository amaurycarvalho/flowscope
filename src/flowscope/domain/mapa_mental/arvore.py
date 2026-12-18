"""Derivação da árvore hierárquica do mapa mental."""

from __future__ import annotations

from dataclasses import dataclass, field

from flowscope.domain.mapa_mental.entities import (
    ROTULOS_GRUPO,
    ElementoMapa,
    GrupoMapa,
    MapaMental,
    RelacaoMapa,
)
from flowscope.domain.mapa_mental.formato import (
    relacoes_do_elemento,
    tags_elemento,
    texto_evidencia,
)


@dataclass(frozen=True)
class NoMapa:
    """Nó derivado do mapa para exibição em árvores."""

    chave: str
    rotulo: str
    filhos: tuple[NoMapa, ...] = field(default_factory=tuple)
    tags: tuple[str, ...] = ()
    detalhe: str = ""


def _filhos_elemento(
    elemento: ElementoMapa, relacoes: tuple[RelacaoMapa, ...]
) -> tuple[NoMapa, ...]:
    """Retorna os nós de detalhe de um elemento."""
    filhos = [
        NoMapa(
            chave=f"{elemento.id}/descricao",
            rotulo="Descrição",
            detalhe=elemento.texto,
        )
    ]
    premissas = list(elemento.premissas)
    if elemento.condicoes_invalidacao:
        premissas.append(
            "Condições de invalidação: "
            + "; ".join(elemento.condicoes_invalidacao)
        )
    if premissas:
        filhos.append(
            NoMapa(
                chave=f"{elemento.id}/premissas",
                rotulo="Premissas",
                detalhe="\n".join(f"• {item}" for item in premissas),
            )
        )
    if elemento.evidencias:
        filhos.append(
            NoMapa(
                chave=f"{elemento.id}/evidencias",
                rotulo="Evidências",
                detalhe="\n".join(
                    f"• {texto_evidencia(e)}" for e in elemento.evidencias
                ),
            )
        )
    conexoes = relacoes_do_elemento(elemento, relacoes)
    if conexoes:
        filhos.append(
            NoMapa(
                chave=f"{elemento.id}/conexoes",
                rotulo="Conexões",
                detalhe="\n".join(f"• {item}" for item in conexoes),
            )
        )
    return tuple(filhos)


def derivar_arvore(mapa: MapaMental) -> NoMapa:
    """Retorna a árvore hierárquica do mapa com raiz no ticker."""
    grupos: list[NoMapa] = []
    por_id = {elemento.id: elemento for elemento in mapa.elementos}
    for grupo in GrupoMapa.valores():
        elementos = [e for e in mapa.elementos if e.grupo is grupo]
        filhos = tuple(
            NoMapa(
                chave=elemento.id,
                rotulo=elemento.titulo,
                filhos=_filhos_elemento(elemento, mapa.relacoes),
                tags=tags_elemento(elemento),
                detalhe=elemento.texto,
            )
            for elemento in elementos
            if elemento.id in por_id
        )
        grupos.append(
            NoMapa(
                chave=grupo.value,
                rotulo=ROTULOS_GRUPO[grupo],
                filhos=filhos,
            )
        )
    return NoMapa(chave="ticker", rotulo=mapa.ticker, filhos=tuple(grupos))
