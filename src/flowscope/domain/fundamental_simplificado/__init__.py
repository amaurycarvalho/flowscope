"""Contexto de domínio da modalidade Graham/Buffett Simplificados."""

from flowscope.domain.fundamental_simplificado.aggregation import (
    agregar_dimensao,
    calcular_cobertura,
    classificar_pontuacao,
    pontuacao_ponderada,
)
from flowscope.domain.fundamental_simplificado.catalog import (
    CriterioSimplificadoDef,
    definicoes_buffett_acoes,
    definicoes_fii_tijolo,
    definicoes_graham_acoes,
    pesos_somam_cem,
)
from flowscope.domain.fundamental_simplificado.classification import (
    classificar_economia_simplificada,
)
from flowscope.domain.fundamental_simplificado.config import (
    GB_SIMPLE_V1,
    ParametrosSimplificados,
    parametros_do_perfil,
)
from flowscope.domain.fundamental_simplificado.decision import (
    CONFIANCA_ALTA,
    CONFIANCA_BAIXA,
    CONFIANCA_INSUFICIENTE,
    CONFIANCA_MEDIA,
    aplicar_tetos_confianca,
    classificar_confianca_base,
    decidir_recomendacao_simplificada,
    matriz_buffett,
    matriz_graham,
)
from flowscope.domain.fundamental_simplificado.engine import avaliar_simplificado
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    SCHEMA_SIMPLIFICADO,
    AvaliacaoSimplificada,
    Bloqueio,
    DadosSimplificado,
    Dimensao,
    DimensaoResultadoSimplificada,
    EstadoCriterio,
    EvidenciaAvaliacao,
    Filosofia,
    PendenciaEssencial,
    Recomendacao,
    ResultadoCriterio,
    ResultadoFilosofiaSimplificado,
)
from flowscope.domain.fundamental_simplificado.scoring import (
    calcular_graham_number,
    calcular_margem,
    mapear_curva,
)

__all__ = [
    "CONFIANCA_ALTA",
    "CONFIANCA_BAIXA",
    "CONFIANCA_INSUFICIENTE",
    "CONFIANCA_MEDIA",
    "GB_SIMPLE_V1",
    "PERFIL_SIMPLIFICADO",
    "SCHEMA_SIMPLIFICADO",
    "AvaliacaoSimplificada",
    "Bloqueio",
    "CriterioSimplificadoDef",
    "DadosSimplificado",
    "Dimensao",
    "DimensaoResultadoSimplificada",
    "EstadoCriterio",
    "EvidenciaAvaliacao",
    "Filosofia",
    "ParametrosSimplificados",
    "PendenciaEssencial",
    "Recomendacao",
    "ResultadoCriterio",
    "ResultadoFilosofiaSimplificado",
    "agregar_dimensao",
    "aplicar_tetos_confianca",
    "avaliar_simplificado",
    "calcular_cobertura",
    "calcular_graham_number",
    "calcular_margem",
    "classificar_confianca_base",
    "classificar_economia_simplificada",
    "classificar_pontuacao",
    "decidir_recomendacao_simplificada",
    "definicoes_buffett_acoes",
    "definicoes_fii_tijolo",
    "definicoes_graham_acoes",
    "mapear_curva",
    "matriz_buffett",
    "matriz_graham",
    "parametros_do_perfil",
    "pesos_somam_cem",
    "pontuacao_ponderada",
]
