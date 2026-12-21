"""Bloqueios de crédito, distribuição, dados e valor intrínseco."""

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fii.metrics import dividendos_ffo
from flowscope.domain.fundamental.bloqueios_base import (
    _bloqueio_continuidade,
    _bloqueio_deterioracao,
    _bloqueio_endividamento,
    _evidencia_bloqueio,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    Bloqueio,
    DimensaoResultado,
    EstadoCriterio,
    Filosofia,
    ParametrosGB,
    Recomendacao,
    ResultadoCriterio,
)


def _bloqueio_credito(
    dados: DadosAvaliacao, parametros: ParametrosGB
) -> Bloqueio:
    """Avalia risco de crédito elevado em papel/FIAGRO/híbrido."""
    aplicavel = dados.classe == "FII" and dados.sub_tipo in (
        "papel",
        "hibrido",
        "fiagro",
    )
    if not aplicavel:
        return Bloqueio(
            id="credito",
            descricao="Risco de crédito elevado",
            aplicavel=False,
            justificativa="Crédito não é critério central da classe.",
        )
    confirmado = _credito_confirmado(dados, parametros)
    return Bloqueio(
        id="credito",
        descricao="Risco de crédito elevado",
        confirmado=confirmado,
        evidencia=_evidencia_bloqueio(
            dados,
            "LTV, inadimplência, renegociação ou concentração com deterioração",
            {
                "ltv": dados.ltv,
                "inadimplencia": dados.inadimplencia,
                "renegociacao": dados.renegociacao,
                "concentracao": dados.concentracao,
            },
            "CONFIRMADO" if confirmado else "NAO_CONFIRMADO",
        ),
    )

def _credito_confirmado(
    dados: DadosAvaliacao, parametros: ParametrosGB
) -> bool:
    """Indica se há evidência confirmada de risco de crédito elevado."""
    if dados.ltv is not None and dados.ltv > parametros.ltv_maximo:
        return True
    deterioracao = dados.extras.get("deterioracao_devedor") is True
    if (
        deterioracao
        and dados.concentracao is not None
        and dados.concentracao > parametros.concentracao_maxima
    ):
        return True
    if dados.inadimplencia is not None and dados.inadimplencia >= Decimal("0.10"):
        return True
    return dados.renegociacao is not None and dados.renegociacao >= Decimal("0.10")

def _bloqueio_distribuicao(dados: DadosAvaliacao) -> Bloqueio:
    """Avalia distribuição sem cobertura sustentável."""
    aplicavel = dados.classe in ("FII", "ACAO", "BDR")
    if not aplicavel:
        return Bloqueio(
            id="distribuicao",
            descricao="Distribuição sem cobertura",
            aplicavel=False,
            justificativa="Classe sem distribuição avaliada.",
        )
    confirmado = dados.extras.get("distribuicao_sem_cobertura_confirmada") is True
    cobertura: Decimal | None = None
    if dados.ffo_12m is not None and dados.dividendos_12m is not None:
        cobertura = dividendos_ffo(dados.dividendos_12m, dados.ffo_12m).valor
    elif dados.distribuicoes_cobertura is not None and dados.classe == "FII":
        cobertura = dados.distribuicoes_cobertura
    if cobertura is not None and cobertura > Decimal(1):
        confirmado = True
    return Bloqueio(
        id="distribuicao",
        descricao="Distribuição sem cobertura",
        confirmado=confirmado,
        evidencia=_evidencia_bloqueio(
            dados,
            "dividendos/FFO > 100% ou distribuição sem cobertura confirmada",
            cobertura,
            "CONFIRMADO" if confirmado else "NAO_CONFIRMADO",
        ),
    )

def _bloqueios_estruturais(
    dados: DadosAvaliacao, parametros: ParametrosGB
) -> tuple[Bloqueio, ...]:
    """Retorna os bloqueios avaliados antes da matriz."""
    return (
        _bloqueio_continuidade(dados),
        _bloqueio_endividamento(dados, parametros),
        _bloqueio_deterioracao(dados),
        _bloqueio_credito(dados, parametros),
        _bloqueio_distribuicao(dados),
    )

def _bloqueio_dados(
    dados: DadosAvaliacao,
    qualidade: DimensaoResultado,
    preco: DimensaoResultado,
) -> Bloqueio | None:
    """Cria bloqueio inconclusivo quando dimensão essencial não conclui."""
    if qualidade.conclusiva and preco.conclusiva:
        return None
    motivos = [d.motivo for d in (qualidade, preco) if not d.conclusiva and d.motivo]
    return Bloqueio(
        id="dados_essenciais",
        descricao="Dados essenciais ausentes ou inconsistentes",
        confirmado=True,
        critico=True,
        efeito=Recomendacao.INCONCLUSIVO,
        evidencia=_evidencia_bloqueio(
            dados,
            "critérios críticos e cobertura mínima",
            "; ".join(motivos) or "Dados insuficientes.",
            "INCONCLUSIVO",
        ),
    )

def _bloqueio_valor_intrinseco(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    criterios: Sequence[ResultadoCriterio],
) -> Bloqueio | None:
    """Registra valor intrínseco não confiável para Buffett."""
    if filosofia is not Filosofia.BUFFETT:
        return None
    criterio = next(
        (c for c in criterios if c.id == "b_valor_intrinseco"), None
    )
    if criterio is None or criterio.estado not in (
        EstadoCriterio.SEM_DADOS,
        EstadoCriterio.CONFLITANTE,
        EstadoCriterio.DESATUALIZADO,
    ):
        return None
    return Bloqueio(
        id="valor_intrinseco",
        descricao="Valor intrínseco não confiável",
        confirmado=True,
        critico=True,
        efeito=Recomendacao.INCONCLUSIVO,
        evidencia=_evidencia_bloqueio(
            dados,
            "insumos essenciais do valuation",
            "ausentes ou inconsistentes",
            "INCONCLUSIVO",
        ),
    )
