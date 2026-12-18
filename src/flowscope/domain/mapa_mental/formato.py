"""Formatação compartilhada de elementos, evidências e relações do mapa."""

from __future__ import annotations

from flowscope.domain.mapa_mental.entities import (
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    Materialidade,
    RelacaoMapa,
)


def texto_evidencia(evidencia: Evidencia) -> str:
    """Retorna uma evidência formatada para exibição em textos e relações."""
    partes = [evidencia.titulo or evidencia.id_fonte]
    if evidencia.data:
        partes.append(evidencia.data)
    if evidencia.caminho_ou_url:
        partes.append(evidencia.caminho_ou_url)
    if evidencia.trecho:
        partes.append(evidencia.trecho)
    return " — ".join(partes)


def relacoes_do_elemento(
    elemento: ElementoMapa, relacoes: tuple[RelacaoMapa, ...]
) -> list[str]:
    """Retorna as relações em que o elemento aparece como origem ou destino."""
    linhas: list[str] = []
    for relacao in relacoes:
        if relacao.origem_id == elemento.id:
            linhas.append(
                f"→ {relacao.destino_id} ({relacao.tipo.value}, "
                f"{relacao.certeza.value}): {relacao.descricao}"
            )
        elif relacao.destino_id == elemento.id:
            linhas.append(
                f"← {relacao.origem_id} ({relacao.tipo.value}, "
                f"{relacao.certeza.value}): {relacao.descricao}"
            )
    return linhas


def tags_elemento(elemento: ElementoMapa) -> tuple[str, ...]:
    """Deriva as tags visuais do elemento a partir do seu conteúdo."""
    tags = [elemento.classificacao.value]
    if elemento.grupo is GrupoMapa.OPORTUNIDADES:
        tags.append("oportunidade")
    if elemento.grupo is GrupoMapa.RISCOS_E_AMEACAS:
        tags.append("risco")
    if elemento.materialidade is Materialidade.ALTA:
        tags.append("alta-materialidade")
    return tuple(tags)
