"""Conexões e contradições entre avaliação e Mapa Mental de IA."""

from collections.abc import Sequence

from flowscope.application.fundamental.mapa_mental_modelos import ConexaoAvaliacao
from flowscope.domain.fundamental import (
    EstadoCriterio,
    Filosofia,
    ResultadoAvaliacao,
    ResultadoFilosofia,
)
from flowscope.domain.mapa_mental import (
    ElementoMapa,
    MapaMental,
    TipoRelacao,
)


def _conexoes_por_evidencia(
    resultado: ResultadoAvaliacao,
    filosofia: Filosofia,
    mapa: MapaMental | None,
) -> tuple[ConexaoAvaliacao, ...]:
    """Cria conexões apenas quando há evidência/fonte comum com o mapa."""
    if mapa is None:
        return ()
    alvo = (
        resultado.resultado_graham
        if filosofia is Filosofia.GRAHAM
        else resultado.resultado_buffett
    )
    if alvo is None:
        return ()
    fontes = _fontes_resultado(alvo)
    elementos = list(mapa.elementos)
    conexoes: list[ConexaoAvaliacao] = []
    for elemento in elementos:
        for evidencia in elemento.evidencias:
            if not _evidencia_casa(evidencia.id_fonte, fontes):
                continue
            conexoes.extend(_ligacoes(elemento, evidencia.id_fonte, fontes))
            break
    return tuple(conexoes)

def _fontes_resultado(resultado: ResultadoFilosofia) -> tuple[str, ...]:
    """Reúne fontes e ids de evidência dos critérios da filosofia."""
    fontes: list[str] = []
    for dimensao in resultado.dimensoes:
        for criterio in dimensao.criterios:
            evidencia = criterio.evidencia
            if evidencia is None:
                continue
            fontes.extend(evidencia.fontes)
            if evidencia.id_fonte:
                fontes.append(evidencia.id_fonte)
    return tuple(dict.fromkeys(fontes))

def _evidencia_casa(id_fonte: str, fontes: Sequence[str]) -> bool:
    """Indica se o id de fonte do mapa aparece nas fontes da avaliação."""
    return bool(id_fonte) and any(
        id_fonte == fonte or id_fonte in fonte or fonte in id_fonte
        for fonte in fontes
    )

def _ligacoes(
    elemento: ElementoMapa,
    id_fonte: str,
    fontes: Sequence[str],
) -> list[ConexaoAvaliacao]:
    """Monta conexões de um elemento para cada fonte compatível."""
    fonte = next(
        (f for f in fontes if id_fonte == f or id_fonte in f or f in id_fonte),
        id_fonte,
    )
    return [
        ConexaoAvaliacao(
            elemento_id=elemento.id,
            titulo=elemento.titulo,
            classificacao=elemento.classificacao,
            evidencia_id=id_fonte,
            fonte=fonte,
        )
    ]

def _linhas_conexoes(
    conexoes: Sequence[ConexaoAvaliacao],
    contradicoes: Sequence[str],
) -> list[str]:
    """Descreve conexões preservando a classificação epistemológica."""
    linhas: list[str] = []
    for conexao in conexoes:
        linhas.append(
            f"- {conexao.titulo} ({conexao.classificacao.value}) — "
            f"evidência {conexao.evidencia_id} / fonte {conexao.fonte}"
        )
    for contradicao in contradicoes:
        linhas.append(f"- Contradição: {contradicao}")
    return linhas

def _contradicoes_criterios(resultado: ResultadoFilosofia) -> list[str]:
    """Lista critérios em estado conflitante."""
    return [
        f"critério {criterio.nome} conflitante"
        for dimensao in resultado.dimensoes
        for criterio in dimensao.criterios
        if criterio.estado is EstadoCriterio.CONFLITANTE
    ]

def _contradicoes_relacoes(
    resultado: ResultadoFilosofia, mapa: MapaMental | None
) -> list[str]:
    """Lista relações contraditórias do mapa ligadas a fontes da avaliação."""
    if mapa is None:
        return []
    fontes = _fontes_resultado(resultado)
    itens: list[str] = []
    for relacao in mapa.relacoes:
        if relacao.tipo is not TipoRelacao.CONTRADICAO:
            continue
        ids = {e.id_fonte for e in relacao.evidencias if e.id_fonte}
        if any(_evidencia_casa(i, fontes) for i in ids):
            itens.append(f"relação contraditória no mapa: {relacao.descricao}")
    return itens

def _contradicoes_mapa(
    resultado: ResultadoFilosofia, mapa: MapaMental | None
) -> tuple[str, ...]:
    """Detecta critérios conflitantes e relações de contradição do mapa."""
    itens = _contradicoes_criterios(resultado)
    itens.extend(_contradicoes_relacoes(resultado, mapa))
    return tuple(dict.fromkeys(itens))
