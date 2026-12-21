"""Helpers de construção e pontuação de critérios simplificados."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fundamental_simplificado.catalog import (
    CriterioSimplificadoDef,
)
from flowscope.domain.fundamental_simplificado.models import (
    DadosSimplificado,
    EstadoCriterio,
    EvidenciaAvaliacao,
    ResultadoCriterio,
)
from flowscope.domain.fundamental_simplificado.scoring import mapear_curva

_ZERO = Decimal(0)
_CEM = Decimal(100)


def montar_criterio(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    estado: EstadoCriterio,
    *,
    escore: Decimal | None = None,
    valor: object | None = None,
    resultado_regra: str = "",
    justificativa: str = "",
    formula: str | None = None,
) -> ResultadoCriterio:
    """Monta um critério com evidência rastreável."""
    formula_final = formula or definicao.formula
    evidencia = EvidenciaAvaliacao(
        criterio=definicao.id,
        formula=formula_final,
        valor_observado=valor,
        valor_normalizado=(
            Decimal(str(valor))
            if isinstance(valor, (int, float, Decimal))
            else None
        ),
        data_referencia=dados.data_referencia,
        fontes=dados.fontes,
        resultado_regra=resultado_regra or estado.value,
        detalhe=definicao.justificativa,
    )
    return ResultadoCriterio(
        id=definicao.id,
        nome=definicao.nome,
        dimensao=definicao.dimensao,
        peso=definicao.peso,
        critico=False,
        estado=estado,
        escore=escore,
        evidencia=evidencia,
        justificativa=justificativa or definicao.justificativa,
    )


def criterio_sem_dados(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    *,
    justificativa: str = "Dado ausente.",
) -> ResultadoCriterio:
    """Retorna critério aplicável sem dado, sem nota zero ou positiva."""
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.SEM_DADOS,
        justificativa=justificativa,
    )


def criterio_nao_aplicavel(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    justificativa: str,
) -> ResultadoCriterio:
    """Retorna critério não aplicável com justificativa obrigatória."""
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.NAO_APLICAVEL,
        justificativa=justificativa,
    )


def criterio_reprovado(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    *,
    valor: object | None,
    justificativa: str,
) -> ResultadoCriterio:
    """Retorna critério reprovado com nota zero."""
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.REPROVADO,
        escore=_ZERO,
        valor=valor,
        justificativa=justificativa,
    )


def criterio_por_curva(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    valor: Decimal | None,
    *,
    invalido: bool = False,
    justificativa_invalido: str = "Valor presente inválido para o critério.",
    justificativa_ausente: str = "Dado ausente.",
) -> ResultadoCriterio:
    """Avalia um critério numérico por curva, distinguindo ausência e invalidade."""
    if invalido:
        return criterio_reprovado(
            dados, definicao, valor=valor, justificativa=justificativa_invalido
        )
    if valor is None:
        return criterio_sem_dados(
            dados, definicao, justificativa=justificativa_ausente
        )
    escore = mapear_curva(valor, definicao.pontos)
    return montar_criterio(
        dados,
        definicao,
        EstadoCriterio.AVALIADO,
        escore=escore,
        valor=valor,
        resultado_regra=f"curva versionada → {escore}",
    )


def criterio_binario_positivo(
    dados: DadosSimplificado,
    definicao: CriterioSimplificadoDef,
    valor: Decimal | None,
    *,
    justificativa_ausente: str = "Dado ausente.",
    justificativa_reprovado: str = "Valor corrente não positivo.",
) -> ResultadoCriterio:
    """Avalia critério binário: presente positivo pontua 100, não positivo reprova."""
    if valor is None:
        return criterio_sem_dados(
            dados, definicao, justificativa=justificativa_ausente
        )
    if valor > _ZERO:
        return montar_criterio(
            dados,
            definicao,
            EstadoCriterio.AVALIADO,
            escore=_CEM,
            valor=valor,
            resultado_regra="valor positivo → 100",
        )
    return criterio_reprovado(
        dados,
        definicao,
        valor=valor,
        justificativa=justificativa_reprovado,
    )


__all__ = [
    "criterio_binario_positivo",
    "criterio_nao_aplicavel",
    "criterio_por_curva",
    "criterio_reprovado",
    "criterio_sem_dados",
    "montar_criterio",
]
