"""Serialização determinística do mapa mental em Markdown."""

from __future__ import annotations

from flowscope.domain.mapa_mental.entities import (
    ROTULOS_GRUPO,
    ElementoMapa,
    EvolucaoMapa,
    GrupoMapa,
    MapaMental,
    RelacaoMapa,
)
from flowscope.domain.mapa_mental.formato import (
    relacoes_do_elemento,
    texto_evidencia,
)


def _linhas_elemento(
    elemento: ElementoMapa, relacoes: tuple[RelacaoMapa, ...]
) -> list[str]:
    """Retorna as linhas Markdown de um elemento."""
    linhas = [
        f"### {elemento.titulo}",
        "",
        f"- Classificação: {elemento.classificacao.value}",
        f"- Confiança: {elemento.confianca:.2f}",
        f"- Materialidade: {elemento.materialidade.value}",
        f"- Horizonte: {elemento.horizonte.value}",
    ]
    if elemento.subgrupo:
        linhas.append(f"- Subgrupo: {elemento.subgrupo}")
    linhas.extend(["", "Descrição:", "", elemento.texto, ""])
    if elemento.premissas:
        linhas.append("Premissas:")
        linhas.extend(f"- {item}" for item in elemento.premissas)
        linhas.append("")
    if elemento.condicoes_invalidacao:
        linhas.append("Condições de invalidação:")
        linhas.extend(f"- {item}" for item in elemento.condicoes_invalidacao)
        linhas.append("")
    if elemento.evidencias:
        linhas.append("Evidências:")
        linhas.extend(
            f"- {texto_evidencia(evidencia)}" for evidencia in elemento.evidencias
        )
        linhas.append("")
    conexoes = relacoes_do_elemento(elemento, relacoes)
    if conexoes:
        linhas.append("Conexões:")
        linhas.extend(f"- {item}" for item in conexoes)
        linhas.append("")
    return linhas


def _linhas_grupo(
    grupo: GrupoMapa,
    elementos: list[ElementoMapa],
    relacoes: tuple[RelacaoMapa, ...],
) -> list[str]:
    """Retorna as linhas Markdown de um agrupamento."""
    linhas = [f"## {ROTULOS_GRUPO[grupo]}", ""]
    if not elementos:
        linhas.extend(["_Sem elementos._", ""])
        return linhas
    for elemento in elementos:
        linhas.extend(_linhas_elemento(elemento, relacoes))
    return linhas


def renderizar_elemento_markdown(
    elemento: ElementoMapa, relacoes: tuple[RelacaoMapa, ...]
) -> str:
    """Retorna o Markdown completo de um elemento e seus detalhes."""
    return "\n".join(_linhas_elemento(elemento, relacoes)).rstrip() + "\n"


def renderizar_grupo_markdown(
    grupo: GrupoMapa,
    elementos: list[ElementoMapa],
    relacoes: tuple[RelacaoMapa, ...],
) -> str:
    """Retorna o Markdown de um grupo com todos os elementos abaixo."""
    return "\n".join(_linhas_grupo(grupo, elementos, relacoes)).rstrip() + "\n"


def _linhas_relacoes(relacoes: tuple[RelacaoMapa, ...]) -> list[str]:
    """Retorna as linhas da seção global de relações."""
    linhas = ["## Relações", ""]
    if not relacoes:
        linhas.append("_Sem relações._")
        return linhas
    for relacao in relacoes:
        evidencias = "; ".join(texto_evidencia(e) for e in relacao.evidencias)
        linhas.append(
            f"- {relacao.origem_id} → {relacao.destino_id} "
            f"({relacao.tipo.value}, {relacao.certeza.value}): "
            f"{relacao.descricao}"
            + (f" — Evidências: {evidencias}" if evidencias else "")
        )
    return linhas


def _linhas_evolucao(evolucao: tuple[EvolucaoMapa, ...]) -> list[str]:
    """Retorna as linhas do histórico de evolução."""
    linhas = ["## Evolução", ""]
    if not evolucao:
        linhas.append("_Sem mudanças registradas._")
        return linhas
    for item in evolucao:
        linhas.append(
            f"- {item.data} [{item.elemento_id}] {item.interpretacao_anterior} "
            f"→ {item.nova_evidencia} ({item.motivo})"
        )
    return linhas


def _linhas_questoes(questoes: tuple[str, ...]) -> list[str]:
    """Retorna as linhas das questões em aberto."""
    linhas = ["## Questões em aberto", ""]
    if not questoes:
        linhas.append("_Sem questões em aberto._")
        return linhas
    linhas.extend(f"- {questao}" for questao in questoes)
    return linhas


def renderizar_markdown(mapa: MapaMental) -> str:
    """Retorna o mapa em Markdown determinístico para cópia e consulta."""
    linhas = [
        f"# Mapa Mental — {mapa.ticker}",
        "",
        f"- Atualizado em: {mapa.atualizado_em}",
        f"- Modelo: {mapa.modelo}",
        f"- Versão do prompt: {mapa.prompt_version}",
        "",
    ]
    for grupo in GrupoMapa.valores():
        elementos = [e for e in mapa.elementos if e.grupo is grupo]
        linhas.extend(_linhas_grupo(grupo, elementos, mapa.relacoes))
    linhas.extend(_linhas_relacoes(mapa.relacoes))
    linhas.append("")
    linhas.extend(_linhas_questoes(mapa.questoes_abertas))
    linhas.append("")
    linhas.extend(_linhas_evolucao(mapa.evolucao))
    return "\n".join(linhas).rstrip() + "\n"
