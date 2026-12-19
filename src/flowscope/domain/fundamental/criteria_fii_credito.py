"""Critérios de crédito, LTV e concentração de FIIs e FIAGROs."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_common import montar_resultado, sem_dados
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _COBERTURA_FFO,
    _CONCENTRACAO,
    _LTV,
    _cobertura_ffo,
    _combinar,
    _rubrica,
    _sub,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    ComposicaoFiagro,
    EstadoCriterio,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import media_disponiveis


def _criterio_inadimplencia(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    *,
    motivo: str,
) -> ResultadoCriterio:
    """Combina inadimplência e renegociação, com menor melhor."""
    inad = _sub(
        dados.inadimplencia,
        (
            (Decimal(0), Decimal(100)),
            (Decimal("0.05"), Decimal(50)),
            (Decimal("0.10"), Decimal(0)),
            (Decimal(1), Decimal(0)),
        ),
    )
    reneg = _sub(
        dados.renegociacao,
        (
            (Decimal(0), Decimal(100)),
            (Decimal("0.10"), Decimal(50)),
            (Decimal("0.25"), Decimal(0)),
            (Decimal(1), Decimal(0)),
        ),
    )
    if inad is None and reneg is None:
        return sem_dados(id_, dados, motivo=motivo, catalogo=catalogo)
    return montar_resultado(
        id_,
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((inad, reneg)),
        dados=dados,
        valor_observado={
            "inadimplencia": dados.inadimplencia,
            "renegociacao": dados.renegociacao,
        },
        resultado_regra="Combinação de inadimplência e renegociação.",
        catalogo=catalogo,
    )

def _criterio_ltv_concentracao(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Combina LTV e concentração da carteira."""
    ltv = _sub(dados.ltv, _LTV)
    concentracao = _sub(dados.concentracao, _CONCENTRACAO)
    if ltv is None and concentracao is None:
        return sem_dados(
            id_,
            dados,
            motivo="LTV e concentração ausentes.",
            catalogo=catalogo,
        )
    return montar_resultado(
        id_,
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((ltv, concentracao)),
        dados=dados,
        valor_observado={"ltv": dados.ltv, "concentracao": dados.concentracao},
        resultado_regra="Combinação de LTV e concentração.",
        catalogo=catalogo,
    )

def _criterio_credito_papel(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Avalia qualidade de crédito e garantias do papel."""
    return _combinar(
        id_,
        dados,
        (dados.credito_qualidade, dados.garantias),
        catalogo,
        motivo="Qualidade dos CRIs, devedores e garantias ausente.",
        resultado_regra="Média de qualidade de crédito e garantias.",
    )

def _comb(id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Combina previsibilidade/cobertura e indexadores/concentração."""
    if "previsibilidade" in id_:
        cobertura = _cobertura_ffo(dados)
        valores = (
            dados.previsibilidade_fii,
            (_sub(cobertura, _COBERTURA_FFO) if cobertura is not None else None),
        )
        return _combinar(
            id_,
            dados,
            valores,
            catalogo,
            motivo="Previsibilidade e cobertura ausentes.",
            resultado_regra="Combinação de previsibilidade e cobertura.",
        )
    valores = (
        dados.indexadores_score,
        _sub(dados.concentracao, _CONCENTRACAO),
    )
    return _combinar(
        id_,
        dados,
        valores,
        catalogo,
        motivo="Indexadores, spreads e concentração ausentes.",
        resultado_regra="Combinação de indexadores e concentração.",
    )

def _criterio_fiagro_credito(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    composicao: ComposicaoFiagro,
) -> ResultadoCriterio:
    """Avalia crédito/garantias/LTV ou participações conforme composição."""
    participacoes = (
        dados.participacoes_qualidade
        if composicao in (ComposicaoFiagro.PARTICIPACOES, ComposicaoFiagro.HIBRIDO)
        else None
    )
    credito = dados.credito_qualidade
    garantias = dados.garantias
    if composicao is ComposicaoFiagro.PARTICIPACOES:
        credito, garantias = participacoes, dados.governanca_fii or dados.governanca
    ltv = _sub(dados.ltv, _LTV)
    componentes = (credito, garantias, ltv)
    if composicao is ComposicaoFiagro.HIBRIDO:
        componentes = (credito, garantias, ltv, participacoes)
    return _combinar(
        id_,
        dados,
        componentes,
        catalogo,
        motivo="Crédito/garantias/LTV ou qualidade das participadas ausente.",
        resultado_regra="Média de crédito, garantias e LTV disponíveis.",
    )

def _criterio_fiagro_producao(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    composicao: ComposicaoFiagro,
) -> ResultadoCriterio:
    """Avalia safra/clima/commodities ou riscos de participações."""
    participacoes = (
        dados.participacoes_qualidade
        if composicao
        in (ComposicaoFiagro.PARTICIPACOES, ComposicaoFiagro.HIBRIDO)
        else None
    )
    if composicao is ComposicaoFiagro.PARTICIPACOES:
        return _rubrica(
            id_,
            dados,
            participacoes,
            catalogo,
            motivo="Riscos das participadas ausentes.",
        )
    riscos = dados.safra_clima_commodities
    if composicao is ComposicaoFiagro.HIBRIDO:
        riscos = media_disponiveis((riscos, participacoes))
    return _rubrica(
        id_,
        dados,
        riscos,
        catalogo,
        motivo="Riscos de safra, clima e commodities ausentes.",
    )
