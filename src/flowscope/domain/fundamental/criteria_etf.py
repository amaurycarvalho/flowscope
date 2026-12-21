"""Critérios determinísticos de ETFs com bloqueio sem look-through."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_common import (
    criterio_mapeado,
    montar_resultado,
    sem_dados,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import EstadoCriterio, ResultadoCriterio
from flowscope.domain.fundamental.scoring import media_disponiveis

_PONTOS_RUBRICA = ((Decimal(0), Decimal(0)), (Decimal(100), Decimal(100)))
_PONTOS_MARGEM = (
    (Decimal(-1), Decimal(0)),
    (Decimal(0), Decimal(0)),
    (Decimal("0.15"), Decimal(50)),
    (Decimal("0.30"), Decimal(100)),
    (Decimal(10), Decimal(100)),
)


def _sem_lookthrough(dados: DadosAvaliacao) -> bool:
    """Indica se o ETF não possui dados de look-through da carteira."""
    return dados.look_through is not True


def _rubrica_ou_sem_dados(
    id_: str,
    dados: DadosAvaliacao,
    valor: Decimal | None,
    catalogo: CatalogoGB,
    *,
    bloqueado: bool = False,
    motivo: str = "Dado de ETF ausente.",
) -> ResultadoCriterio:
    """Aplica rubrica 0-100 ou marca SEM_DADOS."""
    if bloqueado:
        return sem_dados(
            id_,
            dados,
            motivo="Sem look-through dos ativos subjacentes.",
            catalogo=catalogo,
        )
    if valor is None:
        return sem_dados(id_, dados, motivo=motivo, catalogo=catalogo)
    return criterio_mapeado(
        id_,
        dados,
        valor,
        _PONTOS_RUBRICA,
        formula="Rubrica estruturada 0-100.",
        unidade="pontos",
        catalogo=catalogo,
    )


def _criterio_tracking(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Combina tracking error e tracking difference disponíveis."""
    if _sem_lookthrough(dados):
        return _rubrica_ou_sem_dados(
            "e_tracking", dados, None, catalogo, bloqueado=True
        )
    valores = [
        v
        for v in (dados.tracking_error, dados.tracking_difference)
        if v is not None
    ]
    if not valores:
        return sem_dados(
            "e_tracking",
            dados,
            motivo="Tracking error/difference ausente.",
            catalogo=catalogo,
        )
    media = sum(valores, Decimal(0)) / Decimal(len(valores))
    return criterio_mapeado(
        "e_tracking",
        dados,
        media,
        _PONTOS_RUBRICA,
        formula="Média de tracking error e tracking difference.",
        unidade="pontos",
        catalogo=catalogo,
    )


def _criterio_valuation_etf(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia valuation agregado; desconto de NAV não é margem de segurança."""
    if _sem_lookthrough(dados):
        return sem_dados(
            "e_valuation_agregado",
            dados,
            motivo="Valuation agregado exige look-through da carteira.",
            catalogo=catalogo,
        )
    if dados.valuation_agregado is None:
        return sem_dados(
            "e_valuation_agregado",
            dados,
            motivo="Valuation agregado via look-through ausente.",
            catalogo=catalogo,
        )
    margem = dados.valuation_agregado
    return criterio_mapeado(
        "e_valuation_agregado",
        dados,
        margem,
        _PONTOS_MARGEM,
        formula="(valor intrínseco agregado - preço) / valor intrínseco agregado",
        unidade="fração",
        resultado_extra=(
            "Desconto/prêmio frente ao NAV não foi usado como margem de "
            "segurança fundamentalista."
        ),
        catalogo=catalogo,
    )


def _criterio_sanity_etf(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia custos e desvios como sanity check de preço."""
    valores = [
        v
        for v in (
            dados.custos_administracao,
            dados.tracking_error,
            dados.tracking_difference,
        )
        if v is not None
    ]
    if not valores:
        return sem_dados(
            "e_sanity_custos",
            dados,
            motivo="Custos e desvios ausentes.",
            catalogo=catalogo,
        )
    media = sum(valores, Decimal(0)) / Decimal(len(valores))
    return montar_resultado(
        "e_sanity_custos",
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((media,)) or Decimal(0),
        dados=dados,
        valor_observado={"custos_tracking": media},
        resultado_regra="Sanity check de custos e desvios; não é valuation.",
        catalogo=catalogo,
    )


def _criterio_liquidez_etf(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia liquidez e spread do ETF."""
    if _sem_lookthrough(dados):
        return _rubrica_ou_sem_dados(
            "e_liquidez", dados, dados.liquidez_spread_etf, catalogo
        )
    return _rubrica_ou_sem_dados(
        "e_liquidez",
        dados,
        dados.liquidez_spread_etf,
        catalogo,
        motivo="Liquidez e spread do ETF ausentes.",
    )


def criterios_etf(
    dados: DadosAvaliacao,
    catalogo: CatalogoGB = GB_CRITERIA_V1,
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios de qualidade e preço de ETF."""
    bloqueio_lookthrough = _sem_lookthrough(dados)
    return (
        _rubrica_ou_sem_dados(
            "e_ativos_subjacentes",
            dados,
            dados.qualidade_ativos_subjacentes,
            catalogo,
            bloqueado=bloqueio_lookthrough,
            motivo="Qualidade dos ativos subjacentes ausente.",
        ),
        _rubrica_ou_sem_dados(
            "e_concentracao",
            dados,
            dados.concentracao_etf,
            catalogo,
            bloqueado=bloqueio_lookthrough,
            motivo="Concentração/diversificação ausente.",
        ),
        _rubrica_ou_sem_dados(
            "e_custos",
            dados,
            dados.custos_administracao,
            catalogo,
            motivo="Custos de administração ausentes.",
        ),
        _criterio_tracking(dados, catalogo),
        _criterio_liquidez_etf(dados, catalogo),
        _rubrica_ou_sem_dados(
            "e_replicacao_custodia",
            dados,
            dados.replicacao_custodia,
            catalogo,
            motivo="Replicação/custódia/contraparte ausentes.",
        ),
        _rubrica_ou_sem_dados(
            "e_governanca",
            dados,
            dados.governanca_etf,
            catalogo,
            motivo="Governança e qualidade das informações ausentes.",
        ),
        _criterio_valuation_etf(dados, catalogo),
        _criterio_sanity_etf(dados, catalogo),
    )
