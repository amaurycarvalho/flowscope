"""Projeção determinística da avaliação fundamentalista no Mapa Mental."""

from collections.abc import Sequence

from flowscope.application.fundamental.mapa_mental_conexoes import (
    _conexoes_por_evidencia,
    _contradicoes_mapa,
    _linhas_conexoes,
)
from flowscope.application.fundamental.mapa_mental_detalhes import (
    _linhas_conteudo_nucleo,
)
from flowscope.application.fundamental.mapa_mental_evolucao import (
    DESCRICAO_FILOSOFIA,
    _linhas_evolucao,
)
from flowscope.application.fundamental.mapa_mental_modelos import (
    SECAO_AVALIACAO_TITULO,
    ConexaoAvaliacao,
    SecaoAvaliacao,
)
from flowscope.domain.fundamental import (
    Filosofia,
    ResultadoAvaliacao,
)
from flowscope.domain.mapa_mental import (
    MapaMental,
    NoMapa,
    derivar_arvore,
    renderizar_markdown,
)


def _linhas_nucleo(
    resultado: ResultadoAvaliacao,
    filosofia: Filosofia,
    historico: Sequence[ResultadoAvaliacao],
    mapa: MapaMental | None,
) -> tuple[str, tuple[ConexaoAvaliacao, ...], tuple[str, ...]]:
    """Gera o Markdown completo do núcleo e suas conexões."""
    alvo = (
        resultado.resultado_graham
        if filosofia is Filosofia.GRAHAM
        else resultado.resultado_buffett
    )
    linhas = [
        f"### {filosofia.value}",
        "",
        DESCRICAO_FILOSOFIA[filosofia],
        "",
    ]
    if alvo is None:
        linhas.append("- Recomendação: N/A (sem avaliação)")
        return "\n".join(linhas), (), ()
    linhas.extend(_linhas_conteudo_nucleo(alvo))
    linhas.extend(
        ["", "#### Evolução histórica", *_linhas_evolucao(filosofia, resultado, historico)]
    )
    conexoes = _conexoes_por_evidencia(resultado, filosofia, mapa)
    contradicoes = _contradicoes_mapa(alvo, mapa)
    if conexoes or contradicoes:
        linhas.extend(
            ["", "#### Conexões e contradições", *_linhas_conexoes(conexoes, contradicoes)]
        )
    return "\n".join(linhas).rstrip(), conexoes, contradicoes

def construir_secao_avaliacao(
    resultado: ResultadoAvaliacao,
    historico: Sequence[ResultadoAvaliacao] = (),
    mapa: MapaMental | None = None,
) -> SecaoAvaliacao:
    """Constrói a seção determinística com os dois núcleos independentes."""
    nos: list[NoMapa] = []
    conexoes: list[ConexaoAvaliacao] = []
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
    markdown = "\n".join(
        [
            f"## {SECAO_AVALIACAO_TITULO}",
            "",
            nos[0].detalhe,
            "",
            nos[1].detalhe,
        ]
    ).rstrip() + "\n"
    return SecaoAvaliacao(
        titulo=SECAO_AVALIACAO_TITULO,
        nos=tuple(nos),
        markdown=markdown,
        conexoes=tuple(conexoes),
        contradicoes=tuple(dict.fromkeys(contradicoes)),
    )

def renderizar_secao_markdown(
    resultado: ResultadoAvaliacao,
    historico: Sequence[ResultadoAvaliacao] = (),
    mapa: MapaMental | None = None,
) -> str:
    """Retorna apenas o Markdown da seção determinística."""
    return construir_secao_avaliacao(resultado, historico, mapa).markdown

def compor_markdown_com_secao(
    mapa_markdown: str, secao_markdown: str
) -> str:
    """Compõe o mapa de IA e a seção determinística de forma determinística."""
    partes = [parte.rstrip() for parte in (mapa_markdown, secao_markdown) if parte.strip()]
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

def montar_arvore_mapa_com_avaliacao(
    mapa: MapaMental | None,
    resultado: ResultadoAvaliacao | None,
    historico: Sequence[ResultadoAvaliacao] = (),
    ticker: str | None = None,
    texto_orientacao: str = "",
) -> tuple[NoMapa | None, str]:
    """Combina mapa de IA e seção determinística sem alterar ``MapaMental``."""
    if resultado is None:
        if mapa is None:
            return None, ""
        return derivar_arvore(mapa), renderizar_markdown(mapa)
    secao = construir_secao_avaliacao(resultado, historico, mapa)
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
        filhos=(no_secao, *arvore.filhos),
        tags=arvore.tags,
        detalhe=compor_markdown_com_secao(mapa_markdown, secao.markdown),
    )
    return raiz, compor_markdown_com_secao(mapa_markdown, secao.markdown)


__all__ = [
    "SECAO_AVALIACAO_TITULO",
    "ConexaoAvaliacao",
    "SecaoAvaliacao",
    "compor_markdown_com_secao",
    "construir_secao_avaliacao",
    "montar_arvore_mapa_com_avaliacao",
    "renderizar_secao_markdown",
]
