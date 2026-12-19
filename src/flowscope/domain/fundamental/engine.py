"""Orquestração determinística da avaliação Graham e Buffett."""

from datetime import datetime

from flowscope.domain.fundamental.aggregation import agregar_dimensao
from flowscope.domain.fundamental.bloqueios_risco import (
    _bloqueio_dados,
    _bloqueio_valor_intrinseco,
    _bloqueios_estruturais,
)
from flowscope.domain.fundamental.catalog import (
    GB_CRITERIA_V2,
    GB_PARAMS_V2,
    CatalogoGB,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.decision import (
    decidir_recomendacao,
    interpretar_recomendacao,
)
from flowscope.domain.fundamental.engine_criterios import (
    _criterios_por_classe,
    _separar_dimensoes,
)
from flowscope.domain.fundamental.engine_metadados import (
    _entradas_hash,
    _execution_id,
)
from flowscope.domain.fundamental.limitacoes import _limitacoes
from flowscope.domain.fundamental.models import (
    Bloqueio,
    Dimensao,
    DimensaoResultado,
    Filosofia,
    ParametrosGB,
    ResultadoAvaliacao,
    ResultadoFilosofia,
)


def _avaliar_filosofia(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    parametros: ParametrosGB,
    catalogo: CatalogoGB,
    bloqueios: tuple[Bloqueio, ...],
) -> ResultadoFilosofia:
    """Avalia uma filosofia independente e retorna seu resultado."""
    criterios = _criterios_por_classe(dados, filosofia, catalogo)
    qualidade_c, preco_c = _separar_dimensoes(criterios)
    qualidade = agregar_dimensao(Dimensao.QUALIDADE, qualidade_c, parametros)
    preco = agregar_dimensao(Dimensao.PRECO, preco_c, parametros)
    bloqueios_lista = list(bloqueios)
    bloqueio_dados = _bloqueio_dados(dados, qualidade, preco)
    if bloqueio_dados is not None:
        bloqueios_lista.append(bloqueio_dados)
    bloqueio_vi = _bloqueio_valor_intrinseco(dados, filosofia, criterios)
    if bloqueio_vi is not None:
        bloqueios_lista.append(bloqueio_vi)
    recomendacao = decidir_recomendacao(
        filosofia, qualidade, preco, bloqueios_lista, parametros
    )
    interpretacao = interpretar_recomendacao(
        filosofia, recomendacao, qualidade, preco, bloqueios_lista
    )
    confianca = _classificar_confianca(qualidade, preco, parametros)
    return ResultadoFilosofia(
        filosofia=filosofia,
        recomendacao=recomendacao,
        dimensoes=(qualidade, preco),
        bloqueios=tuple(bloqueios_lista),
        interpretacao=interpretacao,
        limitacoes=_limitacoes(dados, filosofia),
        racional=interpretacao,
        confianca=confianca,
    )


def _classificar_confianca(
    qualidade: DimensaoResultado | None,
    preco: DimensaoResultado | None,
    parametros: ParametrosGB,
) -> str:
    """Classifica a confiança pela pior cobertura entre as dimensões."""
    if not (
        qualidade is not None
        and preco is not None
        and getattr(qualidade, "conclusiva", False)
        and getattr(preco, "conclusiva", False)
    ):
        return "INDETERMINADA"
    cobertura = min(qualidade.cobertura, preco.cobertura)
    if cobertura >= parametros.cobertura_minima_confianca_alta:
        return "ALTA"
    return "MEDIA"


def avaliar_dados(
    dados: DadosAvaliacao,
    *,
    parametros: ParametrosGB = GB_PARAMS_V2,
    catalogo: CatalogoGB = GB_CRITERIA_V2,
    execution_id: str | None = None,
    created_at: datetime | None = None,
) -> ResultadoAvaliacao:
    """Executa a avaliação completa de um ativo produzindo o resultado versionado."""
    entradas, hash_total, hash_fin, hash_qual = _entradas_hash(dados)
    bloqueios = _bloqueios_estruturais(dados, parametros)
    graham = _avaliar_filosofia(
        dados, Filosofia.GRAHAM, parametros, catalogo, bloqueios
    )
    buffett = _avaliar_filosofia(
        dados, Filosofia.BUFFETT, parametros, catalogo, bloqueios
    )
    exec_id = execution_id or _execution_id(
        dados,
        hash_total,
        catalogo.versao,
        parametros.versao,
        "GB_VALUATION_V1",
        "GB_ENGINE_V1",
    )
    return ResultadoAvaliacao(
        ticker=dados.ticker,
        classe=dados.classe,
        subtipo=dados.subtipo,
        setor=dados.setor,
        data_referencia=dados.data_referencia,
        preco_referencia=dados.preco,
        criteria_version=catalogo.versao,
        parameters_version=parametros.versao,
        valuation_version="GB_VALUATION_V1",
        engine_version="GB_ENGINE_V1",
        hash_entradas=hash_total,
        hash_dados_financeiros=hash_fin,
        hash_evidencias_qualitativas=hash_qual,
        entradas=entradas,
        fontes=dados.fontes,
        resultado_graham=graham,
        resultado_buffett=buffett,
        limitacoes=tuple(
            dict.fromkeys((*dados.limitacoes, *graham.limitacoes, *buffett.limitacoes))
        ),
        execution_id=exec_id,
        created_at=created_at,
        schema_version=1,
    )
