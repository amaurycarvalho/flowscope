"""Fábricas auxiliares de critérios e evidências."""

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    EstadoCriterio,
    EvidenciaAvaliacao,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import mapear_escore


def criar_evidencia(
    dados: DadosAvaliacao,
    *,
    criterio: str,
    formula: str = "",
    valor_observado: object | None = None,
    valor_normalizado: Decimal | None = None,
    unidade: str = "",
    resultado_regra: str = "",
    fontes: Sequence[str] | None = None,
    id_fonte: str = "",
) -> EvidenciaAvaliacao:
    """Monta uma evidência rastreável com fonte e data de referência."""
    return EvidenciaAvaliacao(
        criterio=criterio,
        formula=formula,
        valor_observado=valor_observado,
        valor_normalizado=valor_normalizado,
        unidade=unidade,
        data_referencia=dados.data_referencia,
        fontes=tuple(fontes if fontes is not None else dados.fontes),
        resultado_regra=resultado_regra,
        id_fonte=id_fonte,
    )


def montar_resultado(
    id_: str,
    *,
    estado: EstadoCriterio,
    escore: Decimal | None = None,
    dados: DadosAvaliacao,
    formula: str = "",
    valor_observado: object | None = None,
    valor_normalizado: Decimal | None = None,
    unidade: str = "",
    resultado_regra: str = "",
    justificativa: str = "",
    fontes: Sequence[str] | None = None,
    id_fonte: str = "",
    catalogo: CatalogoGB = GB_CRITERIA_V1,
) -> ResultadoCriterio:
    """Instancia um resultado de critério com definição do catálogo."""
    definicao = catalogo.por_id(id_)
    if definicao is None:
        raise KeyError(f"Critério não catalogado: {id_}")
    evidencia = criar_evidencia(
        dados,
        criterio=id_,
        formula=formula or definicao.formula,
        valor_observado=valor_observado,
        valor_normalizado=valor_normalizado,
        unidade=unidade,
        resultado_regra=resultado_regra or estado.value,
        fontes=fontes,
        id_fonte=id_fonte,
    )
    return ResultadoCriterio(
        id=definicao.id,
        nome=definicao.nome,
        dimensao=definicao.dimensao,
        peso=definicao.peso,
        critico=definicao.critico,
        estado=estado,
        escore=escore,
        evidencia=evidencia,
        justificativa=justificativa,
    )


def sem_dados(
    id_: str,
    dados: DadosAvaliacao,
    *,
    motivo: str = "Dado ausente na fonte.",
    **kwargs: object,
) -> ResultadoCriterio:
    """Cria um critério aplicável sem dados, sem escore."""
    return montar_resultado(
        id_,
        estado=EstadoCriterio.SEM_DADOS,
        escore=None,
        dados=dados,
        resultado_regra="SEM_DADOS",
        justificativa=motivo,
        **kwargs,
    )


def nao_aplicavel(
    id_: str,
    dados: DadosAvaliacao,
    *,
    justificativa: str,
    **kwargs: object,
) -> ResultadoCriterio:
    """Cria um critério não aplicável com justificativa obrigatória."""
    return montar_resultado(
        id_,
        estado=EstadoCriterio.NAO_APLICAVEL,
        escore=None,
        dados=dados,
        resultado_regra="NAO_APLICAVEL",
        justificativa=justificativa,
        **kwargs,
    )


def criterio_mapeado(
    id_: str,
    dados: DadosAvaliacao,
    valor: Decimal | None,
    pontos: Sequence[tuple[Decimal, Decimal]],
    *,
    reprovado: bool = False,
    direcao: str = "maior_melhor",
    formula: str = "",
    unidade: str = "",
    valor_observado: object | None = None,
    resultado_extra: str = "",
    fontes: Sequence[str] | None = None,
    justificativa_sem_dados: str = "Dado ausente na fonte.",
    catalogo: CatalogoGB = GB_CRITERIA_V1,
) -> ResultadoCriterio:
    """Mapeia um critério por pontos, distinguindo reprovação e ausência."""
    if reprovado:
        return montar_resultado(
            id_,
            estado=EstadoCriterio.REPROVADO,
            escore=Decimal(0),
            dados=dados,
            formula=formula,
            valor_observado=valor if valor_observado is None else valor_observado,
            valor_normalizado=valor,
            unidade=unidade,
            resultado_regra=resultado_extra or "Reprovado pela regra.",
            fontes=fontes,
            catalogo=catalogo,
        )
    escore = mapear_escore(valor, pontos, direcao=direcao)
    if escore is None:
        return sem_dados(
            id_,
            dados,
            motivo=justificativa_sem_dados,
            formula=formula,
            valor_observado=valor_observado,
            unidade=unidade,
            fontes=fontes,
            catalogo=catalogo,
        )
    return montar_resultado(
        id_,
        estado=EstadoCriterio.AVALIADO,
        escore=escore,
        dados=dados,
        formula=formula,
        valor_observado=valor if valor_observado is None else valor_observado,
        valor_normalizado=valor,
        unidade=unidade,
        resultado_regra=resultado_extra or "Interpolação linear dos pontos de corte.",
        fontes=fontes,
        catalogo=catalogo,
    )


def desconto(
    valor_referencia: Decimal | None, preco: Decimal | None
) -> Decimal | None:
    """Calcula a margem ``(valor_referencia - preco) / valor_referencia``."""
    if valor_referencia is None or preco is None or valor_referencia <= 0:
        return None
    return (valor_referencia - preco) / valor_referencia


def atualizar_evidencia(
    resultado: ResultadoCriterio, **kwargs: object
) -> ResultadoCriterio:
    """Substitui campos de evidência sem alterar estado e escore."""
    from dataclasses import replace

    if resultado.evidencia is None:
        return resultado
    evidencia = replace(resultado.evidencia, **kwargs)
    return replace(resultado, evidencia=evidencia)
