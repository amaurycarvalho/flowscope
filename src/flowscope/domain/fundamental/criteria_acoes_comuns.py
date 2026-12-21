"""Componentes compartilhados dos critérios de ações e BDRs."""

from collections.abc import Sequence
from decimal import Decimal

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_common import (
    criterio_mapeado,
    sem_dados,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    Dimensao,
    Filosofia,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import mapear_escore

_CEM = Decimal(100)
_ZERO = Decimal(0)
_PONTOS_IDENTIDADE = ((Decimal(0), Decimal(0)), (Decimal(100), Decimal(100)))
_PONTOS_MARGEM = (
    (Decimal(-1), Decimal(0)),
    (Decimal(0), Decimal(0)),
    (Decimal("0.15"), Decimal(50)),
    (Decimal("0.30"), Decimal(100)),
    (Decimal(10), Decimal(100)),
)
_PONTOS_LIQUIDEZ = (
    (Decimal("0.5"), Decimal(0)),
    (Decimal(1), Decimal(50)),
    (Decimal("1.5"), Decimal(75)),
    (Decimal(2), Decimal(100)),
    (Decimal(1000), Decimal(100)),
)
_PONTOS_DIVIDA_BRUTA = (
    (Decimal(0), Decimal(100)),
    (Decimal("0.3"), Decimal(100)),
    (Decimal("0.5"), Decimal(80)),
    (Decimal(1), Decimal(40)),
    (Decimal("1.5"), Decimal(0)),
    (Decimal(100), Decimal(0)),
)
_PONTOS_DIVIDA_LIQUIDA = _PONTOS_DIVIDA_BRUTA


def _sem_fundamentos_bdr(dados: DadosAvaliacao) -> bool:
    """Indica se um BDR não possui fundamentos da companhia subjacente."""
    if dados.classe != "BDR":
        return False
    if dados.fundamentos_subjacente is False:
        return True
    return all(
        getattr(dados, campo) is None
        for campo in ("pl", "pvp", "lpa", "vpa", "lucro_liquido")
    )

def _estado_sem_fundamentos(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Marca critério de BDR sem fundamentos da subjacente como SEM_DADOS."""
    return sem_dados(
        id_,
        dados,
        motivo="Fundamentos da companhia subjacente indisponíveis.",
        catalogo=catalogo,
    )

def _tem_serie_ou_contagem(
    dados: DadosAvaliacao, serie: tuple[Decimal | None, ...], contagem: int | None
) -> bool:
    """Indica se há série completa ou contagem explícita disponível."""
    return contagem is not None or len(serie) >= 10

def _subescore(
    valor: Decimal | None, pontos: Sequence[tuple[Decimal, Decimal]]
) -> Decimal | None:
    """Mapeia um subitem opcional sem gerar critério próprio."""
    return mapear_escore(valor, pontos)

def _decimal_extra(dados: DadosAvaliacao, campo: str) -> Decimal | None:
    """Lê um campo extra e converte para Decimal quando possível."""
    valor = dados.extras.get(campo)
    if valor is None:
        return None
    try:
        return valor if isinstance(valor, Decimal) else Decimal(str(valor))
    except Exception:
        return None

def _criterio_rubrica(
    id_: str,
    dados: DadosAvaliacao,
    valor: Decimal | None,
    catalogo: CatalogoGB,
    *,
    sem_fundamentos: bool = False,
    motivo: str = "Evidência qualitativa ausente.",
) -> ResultadoCriterio:
    """Avalia uma rubrica qualitativa estruturada de 0 a 100."""
    if sem_fundamentos:
        return _estado_sem_fundamentos(id_, dados, catalogo)
    if valor is None:
        return sem_dados(id_, dados, motivo=motivo, catalogo=catalogo)
    return criterio_mapeado(
        id_,
        dados,
        valor,
        _PONTOS_IDENTIDADE,
        formula="Rubrica estruturada de 0 a 100.",
        unidade="pontos",
        catalogo=catalogo,
    )

def _razao(numerador: Decimal | None, denominador: Decimal | None) -> Decimal | None:
    """Calcula uma razão com denominador positivo, ou ``None``."""
    if numerador is None or denominador is None or denominador <= 0:
        return None
    return numerador / denominador

def _overlay_bdr(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    catalogo: CatalogoGB,
) -> tuple[ResultadoCriterio, ...]:
    """Retorna os critérios de overlay específicos de BDR, se aplicável."""
    if dados.classe != "BDR":
        return ()
    definicoes = [
        c
        for c in catalogo.por_classe("BDR", filosofia)
        if c.id.startswith("bdr_")
    ]
    campos = {
        "bdr_cambio": dados.exposicao_cambial,
        "bdr_proporcao": dados.proporcao_bdr,
        "bdr_jurisdicao": dados.jurisdicao,
        "bdr_governanca": dados.governanca_bdr,
        "bdr_liquidez": dados.liquidez_bdr,
        "bdr_qualidade_info": dados.qualidade_informacao,
    }
    return tuple(
        _criterio_rubrica(
            definicao.id,
            dados,
            campos.get(definicao.id),
            catalogo,
            motivo="Componente do overlay de BDR ausente.",
        )
        for definicao in definicoes
    )

def dimensoes_aplicaveis(dados: DadosAvaliacao) -> tuple[Dimensao, Dimensao]:
    """Retorna as dimensões sempre avaliadas para ações e BDRs."""
    del dados
    return (Dimensao.QUALIDADE, Dimensao.PRECO)
