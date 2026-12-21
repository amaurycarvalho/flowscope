"""Detalhes, conexões e contradições do núcleo simplificado no Mapa Mental."""

from __future__ import annotations

from flowscope.application.fundamental_simplificado.apresentacao import (
    _linhas_dimensao,
    _linhas_riscos,
    texto_recomendacao_simplificada,
)
from flowscope.domain.fundamental.models_base import EstadoCriterio
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
    ResultadoFilosofiaSimplificado,
)
from flowscope.domain.mapa_mental import ElementoMapa, MapaMental


def fmt_decimal(valor: object) -> str:
    """Formata decimal com duas casas, ou ``N/A``."""
    if valor is None:
        return "N/A"
    try:
        return f"{valor:.2f}"  # type: ignore[union-attr]
    except (TypeError, ValueError):
        return str(valor)


def _fontes_resultado(
    resultado: ResultadoFilosofiaSimplificado,
) -> tuple[str, ...]:
    """Reúne fontes e ids de evidência dos critérios avaliados."""
    itens: list[str] = []
    for dimensao in resultado.dimensoes:
        for criterio in dimensao.criterios:
            evidencia = criterio.evidencia
            if evidencia is None:
                continue
            itens.extend(evidencia.fontes)
            if evidencia.id_fonte:
                itens.append(evidencia.id_fonte)
    if not itens:
        return ()
    return tuple(dict.fromkeys(itens))


def _contradicoes(
    resultado: ResultadoFilosofiaSimplificado,
) -> tuple[str, ...]:
    """Lista critérios conflitantes do núcleo."""
    itens = [
        f"critério {criterio.nome} conflitante"
        for dimensao in resultado.dimensoes
        for criterio in dimensao.criterios
        if criterio.estado is EstadoCriterio.CONFLITANTE
    ]
    return tuple(dict.fromkeys(itens))


def _fonte_casa(id_fonte: str, fontes: tuple[str, ...]) -> bool:
    """Indica se a fonte do mapa aparece nas fontes da avaliação."""
    return any(
        id_fonte == fonte or id_fonte in fonte or fonte in id_fonte
        for fonte in fontes
    )


def _conexao_elemento(
    elemento: ElementoMapa, fontes: tuple[str, ...]
) -> str | None:
    """Monta conexão de um elemento do mapa quando há fonte comum."""
    for evidencia in elemento.evidencias:
        id_fonte = evidencia.id_fonte
        if id_fonte and _fonte_casa(id_fonte, fontes):
            valor = getattr(
                elemento.classificacao,
                "value",
                str(elemento.classificacao),
            )
            return (
                f"- {elemento.titulo} ({valor}) — evidência {id_fonte}"
            )
    return None


def conexoes_mapa(
    resultado: ResultadoFilosofiaSimplificado,
    mapa: MapaMental | None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Gera conexões por fonte comum e contradições de critérios."""
    contradicoes = _contradicoes(resultado)
    if mapa is None:
        return (), contradicoes
    fontes = _fontes_resultado(resultado)
    conexoes = [
        conexao
        for elemento in mapa.elementos
        if (conexao := _conexao_elemento(elemento, fontes)) is not None
    ]
    return tuple(conexoes), contradicoes


def linhas_conteudo_nucleo(
    resultado: AvaliacaoSimplificada,
    alvo: ResultadoFilosofiaSimplificado,
) -> list[str]:
    """Monta conteúdo completo do núcleo, com perfil, confiança e limitações."""
    data_ref = (
        resultado.data_referencia.isoformat()
        if resultado.data_referencia
        else "N/A"
    )
    linhas = [
        f"- Recomendação atual: {texto_recomendacao_simplificada(alvo)}",
        f"- Confiança global: {alvo.confianca}",
        f"- Data de referência: {data_ref}",
        f"- Interpretação: {alvo.interpretacao}",
        *_linhas_dimensao(alvo.qualidade),
        *_linhas_dimensao(alvo.preco),
        "",
        "#### Critérios",
        *(
            f"- {criterio.nome} [{criterio.estado.value}]; peso "
            f"{criterio.peso}; escore {fmt_decimal(criterio.escore)}; "
            f"{criterio.justificativa}"
            for dimensao in alvo.dimensoes
            for criterio in dimensao.criterios
        ),
        "",
        "#### Aproximações",
        *(
            [f"- {item}" for item in alvo.aproximacoes]
            or ["- Sem aproximações registradas."]
        ),
        "",
        "#### Pendências essenciais",
        *(
            [f"- {p.descricao}" for p in alvo.pendencias_essenciais]
            or ["- Sem pendências essenciais."]
        ),
        "",
        *_linhas_riscos(alvo),
        "",
        "#### Limitações",
        *(
            [f"- {item}" for item in alvo.limitacoes]
            or ["- Sem limitações registradas."]
        ),
    ]
    return linhas


__all__ = ["conexoes_mapa", "fmt_decimal", "linhas_conteudo_nucleo"]
