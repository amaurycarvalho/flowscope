"""Critérios imobiliários de FIIs de tijolo e híbrido."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_common import criterio_mapeado
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _CONCENTRACAO,
    _P_FFO,
    _PVP,
    _VACANCIA,
    _combinar,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import ResultadoCriterio


def _criterio_imoveis(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Combina qualidade dos imóveis, localização e atualidade do laudo."""
    laudo = None
    if dados.laudo_atual is True:
        laudo = Decimal(100)
    elif dados.laudo_atual is False:
        laudo = Decimal(20)
    return _combinar(
        id_,
        dados,
        (
            dados.qualidade_imoveis,
            dados.localizacao,
            laudo,
        ),
        catalogo,
        motivo="Qualidade dos imóveis/laudos ausente.",
        resultado_regra="Média de imóveis, localização e laudo.",
    )

def _criterio_vacancia(
    id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia vacância física e financeira."""
    return criterio_mapeado(
        id_,
        dados,
        dados.vacancia,
        _VACANCIA,
        formula="vacância física e financeira",
        unidade="fração",
        justificativa_sem_dados="Vacância ausente.",
        catalogo=catalogo,
    )

def _criterio_concentracao(
    id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB, *, motivo: str
) -> ResultadoCriterio:
    """Avalia concentração por imóvel, região ou locatário."""
    return criterio_mapeado(
        id_,
        dados,
        dados.concentracao,
        _CONCENTRACAO,
        formula="concentração",
        unidade="fração",
        justificativa_sem_dados=motivo,
        catalogo=catalogo,
    )

def _criterio_contratos(
    id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Combina contratos e garantias contratuais."""
    return _combinar(
        id_,
        dados,
        (dados.contratos_duracao, dados.garantias_contratuais),
        catalogo,
        motivo="Contratos e garantias ausentes.",
        resultado_regra="Média de contratos e garantias.",
    )

def _criterio_sanity_pvp(
    id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia P/VP como sanity check."""
    return criterio_mapeado(
        id_,
        dados,
        dados.pvp,
        _PVP,
        formula="P/VP",
        unidade="x",
        justificativa_sem_dados="P/VP ausente.",
        catalogo=catalogo,
    )

def _criterio_p_ffo(
    id_: str, dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia P/FFO."""
    return criterio_mapeado(
        id_,
        dados,
        dados.p_ffo,
        _P_FFO,
        formula="preço / FFO por cota",
        unidade="x",
        justificativa_sem_dados="P/FFO ausente.",
        catalogo=catalogo,
    )
