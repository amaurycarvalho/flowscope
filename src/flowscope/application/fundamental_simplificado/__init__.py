"""Aplicação da modalidade Graham/Buffett Simplificados."""

from flowscope.application.fundamental_simplificado.adapter import (
    dados_de_analise_simplificado,
    dados_simplificados_de_analise,
)
from flowscope.application.fundamental_simplificado.apresentacao import (
    detalhar_avaliacao_completa,
    detalhar_avaliacao_simplificada,
    detalhar_filosofia_simplificada,
    texto_recomendacao_simplificada,
    textos_recomendacoes_simplificadas,
)
from flowscope.application.fundamental_simplificado.mapa_mental import (
    construir_secao_avaliacao_simplificada,
    montar_arvore_mapa_com_avaliacao_simplificada,
    renderizar_secao_markdown_simplificada,
)
from flowscope.application.fundamental_simplificado.perfis import (
    PERFIL_COMPLETO,
    PERFIS_DISPONIVEIS,
    ProvedorPerfisFundamental,
)
from flowscope.application.fundamental_simplificado.service import (
    AvaliacaoFundamentalSimplificadaService,
    EvolucaoSimplificada,
)

__all__ = [
    "PERFIL_COMPLETO",
    "PERFIS_DISPONIVEIS",
    "AvaliacaoFundamentalSimplificadaService",
    "EvolucaoSimplificada",
    "ProvedorPerfisFundamental",
    "construir_secao_avaliacao_simplificada",
    "dados_de_analise_simplificado",
    "dados_simplificados_de_analise",
    "detalhar_avaliacao_completa",
    "detalhar_avaliacao_simplificada",
    "detalhar_filosofia_simplificada",
    "montar_arvore_mapa_com_avaliacao_simplificada",
    "renderizar_secao_markdown_simplificada",
    "texto_recomendacao_simplificada",
    "textos_recomendacoes_simplificadas",
]
