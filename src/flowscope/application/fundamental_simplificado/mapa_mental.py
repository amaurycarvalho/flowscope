"""Projeção determinística do perfil simplificado no Mapa Mental."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from flowscope.application.fundamental_simplificado.mapa_mental_detalhes import (
    conexoes_mapa,
    linhas_conteudo_nucleo,
)
from flowscope.application.fundamental_simplificado.mapa_mental_evolucao import (
    linhas_evolucao,
)
from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)
from flowscope.domain.mapa_mental import (
    MapaMental,
    NoMapa,
    derivar_arvore,
    renderizar_markdown,
)

SECAO_AVALIACAO_TITULO = "Análise fundamentalista"

_DESCRICAO = {
    Filosofia.GRAHAM: (
        "Benjamin Graham prioriza solidez financeira, margem de segurança e "
        "proteção contra perda permanente de capital."
    ),
    Filosofia.BUFFETT: (
        "Warren Buffett prioriza qualidade econômica, rentabilidade "
        "consistente e margem de segurança."
    ),
}


@dataclass(frozen=True)
class SecaoAvaliacaoSimplificada:
    """View-model determinístico da seção simplificada no Mapa Mental."""

    titulo: str
    nos: tuple[NoMapa, ...]
    markdown: str
    conexoes: tuple[str, ...] = ()
    contradicoes: tuple[str, ...] = ()


def _linhas_nucleo(
    resultado: AvaliacaoSimplificada,
    filosofia: Filosofia,
    historico: Sequence[AvaliacaoSimplificada],
    mapa: MapaMental | None,
) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """Gera Markdown do núcleo simplificado e suas conexões."""
    alvo = (
        resultado.resultado_graham
        if filosofia is Filosofia.GRAHAM
        else resultado.resultado_buffett
    )
    linhas = [f"### {filosofia.value}", "", _DESCRICAO[filosofia], ""]
    if alvo is None:
        linhas.append("- Recomendação: N/A (sem avaliação)")
        return "\n".join(linhas), (), ()
    linhas.extend(linhas_conteudo_nucleo(resultado, alvo))
    linhas.extend(
        [
            "",
            "#### Evolução histórica",
            *linhas_evolucao(filosofia, resultado, historico),
        ]
    )
    conexoes, contradicoes = conexoes_mapa(alvo, mapa)
    if conexoes or contradicoes:
        linhas.append("")
        linhas.append("#### Conexões e contradições")
        linhas.extend(conexoes)
        linhas.extend(f"- Contradição: {item}" for item in contradicoes)
    return "\n".join(linhas).rstrip(), conexoes, contradicoes


def construir_secao_avaliacao_simplificada(
    resultado: AvaliacaoSimplificada,
    historico: Sequence[AvaliacaoSimplificada] = (),
    mapa: MapaMental | None = None,
) -> SecaoAvaliacaoSimplificada:
    """Constrói a seção determinística com os dois núcleos independentes."""
    nos: list[NoMapa] = []
    conexoes: list[str] = []
    contradicoes: list[str] = []
    for filosofia in (Filosofia.GRAHAM, Filosofia.BUFFETT):
        texto, conex, contra = _linhas_nucleo(
            resultado, filosofia, historico, mapa
        )
        conexoes.extend(conex)
        contradicoes.extend(contra)
        nos.append(
            NoMapa(
                chave=f"avaliacao-{filosofia.value.lower()}",
                rotulo=filosofia.value,
                tags=("fundamental", "avaliacao"),
                detalhe=texto,
            )
        )
    markdown = (
        "\n".join(
            [
                f"## {SECAO_AVALIACAO_TITULO}",
                "",
                nos[0].detalhe,
                "",
                nos[1].detalhe,
            ]
        ).rstrip()
        + "\n"
    )
    return SecaoAvaliacaoSimplificada(
        titulo=SECAO_AVALIACAO_TITULO,
        nos=tuple(nos),
        markdown=markdown,
        conexoes=tuple(dict.fromkeys(conexoes)),
        contradicoes=tuple(dict.fromkeys(contradicoes)),
    )


def renderizar_secao_markdown_simplificada(
    resultado: AvaliacaoSimplificada,
    historico: Sequence[AvaliacaoSimplificada] = (),
    mapa: MapaMental | None = None,
) -> str:
    """Retorna apenas o Markdown da seção simplificada."""
    return construir_secao_avaliacao_simplificada(
        resultado, historico, mapa
    ).markdown


def compor_markdown_com_secao(
    mapa_markdown: str, secao_markdown: str
) -> str:
    """Compõe mapa de IA e seção determinística de forma determinística."""
    partes = [
        parte.rstrip()
        for parte in (mapa_markdown, secao_markdown)
        if parte.strip()
    ]
    if not partes:
        return ""
    return "\n\n".join(partes) + "\n"


def _no_orientacao(texto: str) -> NoMapa | None:
    """Cria nó de orientação quando o texto for informado."""
    if not texto.strip():
        return None
    return NoMapa(
        chave="orientacao",
        rotulo=texto,
        tags=("orientacao",),
    )


def montar_arvore_mapa_com_avaliacao_simplificada(
    mapa: MapaMental | None,
    resultado: AvaliacaoSimplificada | None,
    historico: Sequence[AvaliacaoSimplificada] = (),
    ticker: str | None = None,
    texto_orientacao: str = "",
) -> tuple[NoMapa | None, str]:
    """Combina mapa de IA e seção simplificada sem alterar ``MapaMental``."""
    if resultado is None:
        if mapa is None:
            return None, ""
        return derivar_arvore(mapa), renderizar_markdown(mapa)
    secao = construir_secao_avaliacao_simplificada(
        resultado, historico, mapa
    )
    no_secao = NoMapa(
        chave="avaliacao-fundamentalista",
        rotulo=SECAO_AVALIACAO_TITULO,
        filhos=secao.nos,
        tags=("fundamental",),
        detalhe=secao.markdown,
    )
    mapa_markdown = renderizar_markdown(mapa) if mapa is not None else ""
    if mapa is None:
        filhos = [no_secao]
        orientacao = _no_orientacao(texto_orientacao)
        if orientacao is not None:
            filhos.append(orientacao)
        raiz = NoMapa(
            chave="ticker",
            rotulo=ticker or resultado.ticker,
            filhos=tuple(filhos),
            detalhe=compor_markdown_com_secao("", secao.markdown),
        )
        return raiz, secao.markdown
    arvore = derivar_arvore(mapa)
    raiz = NoMapa(
        chave=arvore.chave,
        rotulo=arvore.rotulo,
        filhos=(*arvore.filhos, no_secao),
        tags=arvore.tags,
        detalhe=compor_markdown_com_secao(mapa_markdown, secao.markdown),
    )
    return raiz, compor_markdown_com_secao(mapa_markdown, secao.markdown)


__all__ = [
    "SECAO_AVALIACAO_TITULO",
    "SecaoAvaliacaoSimplificada",
    "compor_markdown_com_secao",
    "construir_secao_avaliacao_simplificada",
    "montar_arvore_mapa_com_avaliacao_simplificada",
    "renderizar_secao_markdown_simplificada",
]
