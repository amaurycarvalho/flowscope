"""Classificação de caso, critérios e pendências do perfil simplificado."""

from __future__ import annotations

from flowscope.domain.fundamental.models_base import Filosofia
from flowscope.domain.fundamental_simplificado.classification import (
    BANCO,
    SEGURADORA,
    classificar_economia_simplificada,
)
from flowscope.domain.fundamental_simplificado.config import (
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.criteria_acoes import (
    criterios_acoes,
    criterios_bdr_inconclusiva,
    criterios_financeira_inconclusiva,
)
from flowscope.domain.fundamental_simplificado.criteria_classes import (
    criterios_classe_inconclusiva,
)
from flowscope.domain.fundamental_simplificado.criteria_fii import (
    criterios_fii_tijolo,
)
from flowscope.domain.fundamental_simplificado.models import ResultadoCriterio
from flowscope.domain.fundamental_simplificado.models_dados import (
    DadosSimplificado,
    PendenciaEssencial,
)


def classificar_caso(dados: DadosSimplificado) -> str:
    """Classifica o ativo no caso de avaliação do perfil simplificado."""
    classe = dados.classe_normalizada
    if classe == "ACAO":
        economia = classificar_economia_simplificada(
            dados.setor, dados.subsetor, dados.classe_economica
        )
        if economia in (BANCO, SEGURADORA):
            return "acao_financeira"
        return "acao_nao_financeira"
    if classe == "BDR":
        return "bdr"
    if classe == "FII":
        return _caso_fii(dados.sub_tipo)
    if classe == "ETF":
        return "etf"
    return "desconhecido"


def _caso_fii(subtipo: str) -> str:
    """Mapeia subtipo de FII para o caso de avaliação."""
    mapa = {
        "tijolo": "fii_tijolo",
        "papel": "fii_papel",
        "hibrido": "fii_hibrido",
        "fiagro": "fiagro",
        "fiinfra": "fiinfra",
    }
    return mapa.get(subtipo, "fii_desconhecido")


def criterios_por_caso(
    dados: DadosSimplificado,
    filosofia: Filosofia,
    caso: str,
    parametros: ParametrosSimplificados,
) -> tuple[ResultadoCriterio, ...]:
    """Seleciona critérios atômicos conforme caso e filosofia."""
    if caso == "acao_nao_financeira":
        return criterios_acoes(dados, filosofia, parametros)
    if caso == "acao_financeira":
        return criterios_financeira_inconclusiva(dados, filosofia)
    if caso == "bdr":
        return criterios_bdr_inconclusiva(dados, filosofia)
    if caso == "fii_tijolo":
        return criterios_fii_tijolo(dados, filosofia)
    return criterios_classe_inconclusiva(dados, filosofia)


def _pendencia(
    identificador: str, descricao: str, *, impeditiva: bool = True
) -> PendenciaEssencial:
    """Cria pendência essencial padronizada."""
    return PendenciaEssencial(
        id=identificador,
        descricao=descricao,
        impeditiva=impeditiva,
        limita_confianca=True,
        bloqueia_excelente=True,
    )


def pendencias_por_caso(caso: str) -> tuple[PendenciaEssencial, ...]:
    """Retorna pendências essenciais inerentes ao caso."""
    if caso in ("bdr", "acao_financeira"):
        return _pendencias_risco_classe(caso)
    return _pendencias_estruturais(caso)


def _pendencias_risco_classe(caso: str) -> tuple[PendenciaEssencial, ...]:
    """Retorna pendências impeditivas de BDR ou instituição financeira."""
    if caso == "bdr":
        return (
            _pendencia(
                "bdr_subjacente",
                "BDR sem fundamentos da empresa subjacente.",
            ),
        )
    return (
        _pendencia(
            "financeira_regulatorio",
            "Banco/seguradora sem indicadores regulatórios/setoriais essenciais.",
        ),
    )


def _pendencias_estruturais(caso: str) -> tuple[PendenciaEssencial, ...]:
    """Retorna pendências dos demais casos de avaliação."""
    mapa = {
        "fii_tijolo": (
            "fii_tijolo_imobiliario",
            (
                "FII de tijolo sem qualidade/localização, laudos, "
                "concentração, contratos, garantias e governança."
            ),
            False,
        ),
        "fii_papel": (
            "fii_papel_credito",
            (
                "FII de papel sem crédito, garantias, LTV, inadimplência, "
                "concentração e renegociação."
            ),
            True,
        ),
        "fii_hibrido": (
            "fii_hibrido_composicao",
            "FII híbrido sem composição ponderada conhecida.",
            True,
        ),
        "fiagro": (
            "fiagro_composicao",
            "FIAGRO sem composição predominante e riscos dos ativos.",
            True,
        ),
        "fiinfra": (
            "fiinfra_dados",
            "FIINFRA sem dados específicos de concessões e regulação.",
            True,
        ),
        "etf": (
            "etf_look_through",
            "ETF sem composição/look-through dos ativos subjacentes.",
            True,
        ),
        "fii_desconhecido": (
            "fii_subtipo_desconhecido",
            "Subtipo de FII desconhecido; sem critérios aplicáveis.",
            True,
        ),
        "desconhecido": (
            "classe_desconhecida",
            "Classe desconhecida sem critérios aplicáveis.",
            True,
        ),
    }
    item = mapa.get(caso)
    if item is None:
        return ()
    return (_pendencia(item[0], item[1], impeditiva=item[2]),)


__all__ = ["classificar_caso", "criterios_por_caso", "pendencias_por_caso"]
