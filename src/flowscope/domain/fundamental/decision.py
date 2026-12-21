"""Motor de precedência e matrizes de decisão Graham e Buffett."""

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.catalog import GB_PARAMS_V2
from flowscope.domain.fundamental.models import (
    Bloqueio,
    DimensaoResultado,
    Filosofia,
    ParametrosGB,
    Recomendacao,
)

_NOVENTA = Decimal(90)
_OITENTA_NOVE = Decimal("89.999")
_SESSENTA = Decimal(60)
_SETENTA_CINCO = Decimal(75)


def matriz_graham(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosGB = GB_PARAMS_V2,
) -> Recomendacao:
    """Aplica a matriz de decisão de Graham a dimensões conclusivas."""
    if qualidade < parametros.qualidade_minima_graham:
        return Recomendacao.EVITAR
    if qualidade >= parametros.faixas[1][1]:
        if preco >= parametros.preco_minimo_graham:
            return _oportunidade(qualidade, preco, parametros)
        return Recomendacao.AGUARDAR
    if preco >= parametros.preco_excepcional_graham:
        return Recomendacao.OPORTUNIDADE
    return Recomendacao.AGUARDAR


def matriz_buffett(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosGB = GB_PARAMS_V2,
) -> Recomendacao:
    """Aplica a matriz de decisão de Buffett a dimensões conclusivas."""
    if qualidade < parametros.qualidade_minima_buffett:
        return Recomendacao.EVITAR
    if preco >= parametros.preco_minimo_buffett:
        return _oportunidade(qualidade, preco, parametros)
    return Recomendacao.AGUARDAR


def _oportunidade(
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosGB,
) -> Recomendacao:
    """Distingue ``Oportunidade`` de ``Excelente oportunidade`` nos limites."""
    if qualidade >= _NOVENTA and preco >= _NOVENTA:
        return Recomendacao.EXCELENTE
    return Recomendacao.OPORTUNIDADE


def matriz_decisao(
    filosofia: Filosofia,
    qualidade: Decimal,
    preco: Decimal,
    parametros: ParametrosGB = GB_PARAMS_V2,
) -> Recomendacao:
    """Despacha a matriz conforme a filosofia."""
    if filosofia is Filosofia.BUFFETT:
        return matriz_buffett(qualidade, preco, parametros)
    return matriz_graham(qualidade, preco, parametros)


def bloqueio_confirmado_evita(bloqueios: Sequence[Bloqueio]) -> Bloqueio | None:
    """Retorna o primeiro bloqueio crítico confirmado que produz Evitar."""
    for bloqueio in bloqueios:
        if (
            bloqueio.aplicavel
            and bloqueio.confirmado
            and bloqueio.critico
            and bloqueio.efeito is Recomendacao.EVITAR
        ):
            return bloqueio
    return None


def bloqueio_inconclusivo(bloqueios: Sequence[Bloqueio]) -> Bloqueio | None:
    """Retorna bloqueio crítico que impede conclusão sem produzir Evitar."""
    for bloqueio in bloqueios:
        if not bloqueio.aplicavel or not bloqueio.critico:
            continue
        if bloqueio.confirmado and bloqueio.efeito is Recomendacao.INCONCLUSIVO:
            return bloqueio
        if bloqueio.indicio and not bloqueio.confirmado:
            return bloqueio
    return None


def dados_impedem_conclusao(
    qualidade: DimensaoResultado | None,
    preco: DimensaoResultado | None,
) -> bool:
    """Indica se dimensões ausentes ou não conclusivas impedem a matriz."""
    if qualidade is None or preco is None:
        return True
    return not (qualidade.conclusiva and preco.conclusiva)


def decidir_recomendacao(
    filosofia: Filosofia,
    qualidade: DimensaoResultado | None,
    preco: DimensaoResultado | None,
    bloqueios: Sequence[Bloqueio] = (),
    parametros: ParametrosGB = GB_PARAMS_V2,
) -> Recomendacao:
    """Aplica a precedência: Evitar confirmado, Inconclusivo, depois matriz."""
    if bloqueio_confirmado_evita(bloqueios) is not None:
        return Recomendacao.EVITAR
    if bloqueio_inconclusivo(bloqueios) is not None:
        return Recomendacao.INCONCLUSIVO
    if dados_impedem_conclusao(qualidade, preco):
        return Recomendacao.INCONCLUSIVO
    assert qualidade is not None and preco is not None
    assert qualidade.pontuacao is not None and preco.pontuacao is not None
    return matriz_decisao(
        filosofia, qualidade.pontuacao, preco.pontuacao, parametros
    )


def interpretar_recomendacao(
    filosofia: Filosofia,
    recomendacao: Recomendacao,
    qualidade: DimensaoResultado | None,
    preco: DimensaoResultado | None,
    bloqueios: Sequence[Bloqueio] = (),
) -> str:
    """Produz a explicação textual determinística da recomendação."""
    evita = bloqueio_confirmado_evita(bloqueios)
    if evita is not None:
        return f"Evitar por bloqueio confirmado: {evita.descricao}."
    inconclusivo = bloqueio_inconclusivo(bloqueios)
    if inconclusivo is not None:
        return (
            "Inconclusivo: incerteza impediu a decisão "
            f"({inconclusivo.descricao})."
        )
    if dados_impedem_conclusao(qualidade, preco):
        motivos = [
            d.motivo
            for d in (qualidade, preco)
            if d is not None and not d.conclusiva and d.motivo
        ]
        detalhe = " ".join(motivos) or "Dados essenciais insuficientes."
        return f"Inconclusivo: {detalhe}"
    assert qualidade is not None and preco is not None
    return (
        f"{filosofia.value}: Qualidade {qualidade.classificacao} "
        f"({qualidade.pontuacao}) e Preço {preco.classificacao} "
        f"({preco.pontuacao}) produzem {recomendacao.value}."
    )
