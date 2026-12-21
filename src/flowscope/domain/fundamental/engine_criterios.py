"""Seleção de critérios por classe e subtipo."""

from collections.abc import Sequence

from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_acoes import (
    criterios_buffett_acoes,
    criterios_graham_acoes,
)
from flowscope.domain.fundamental.criteria_etf import criterios_etf
from flowscope.domain.fundamental.criteria_fii import (
    criterios_fiagro,
    criterios_fiagro_buffett,
    criterios_fii_papel_buffett,
    criterios_fii_papel_graham,
    criterios_fii_tijolo_buffett,
    criterios_fii_tijolo_graham,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    Dimensao,
    Filosofia,
    ResultadoCriterio,
)


def _criterios_por_classe(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    catalogo: CatalogoGB,
) -> tuple[ResultadoCriterio, ...]:
    """Seleciona os critérios da filosofia conforme classe e subtipo."""
    classe = dados.classe
    if classe in ("ACAO", "BDR", "DESCONHECIDO"):
        if classe == "DESCONHECIDO":
            return ()
        if filosofia is Filosofia.GRAHAM:
            return criterios_graham_acoes(dados, catalogo)
        return criterios_buffett_acoes(dados, catalogo)
    if classe == "ETF":
        return criterios_etf(dados, catalogo)
    if classe == "FII":
        return _criterios_fii(dados, filosofia, catalogo)
    return ()

def _criterios_fii(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    catalogo: CatalogoGB,
) -> tuple[ResultadoCriterio, ...]:
    """Seleciona critérios FII/FIAGRO/FIINFRA por subtipo."""
    subtipo = dados.sub_tipo
    if subtipo == "papel":
        fn = (
            criterios_fii_papel_graham
            if filosofia is Filosofia.GRAHAM
            else criterios_fii_papel_buffett
        )
        return fn(dados, catalogo)
    if subtipo == "tijolo":
        fn = (
            criterios_fii_tijolo_graham
            if filosofia is Filosofia.GRAHAM
            else criterios_fii_tijolo_buffett
        )
        return fn(dados, catalogo)
    if subtipo == "hibrido":
        return _criterios_fii_hibrido(dados, filosofia, catalogo)
    if subtipo in ("fiagro", "fiinfra"):
        fn = (
            criterios_fiagro
            if filosofia is Filosofia.GRAHAM
            else criterios_fiagro_buffett
        )
        return fn(dados, catalogo)
    return ()

def _criterios_fii_hibrido(
    dados: DadosAvaliacao,
    filosofia: Filosofia,
    catalogo: CatalogoGB,
) -> tuple[ResultadoCriterio, ...]:
    """Combina blocos de papel e tijolo para FII híbrido."""
    if filosofia is Filosofia.GRAHAM:
        return (
            *criterios_fii_papel_graham(dados, catalogo),
            *criterios_fii_tijolo_graham(dados, catalogo),
        )
    return (
        *criterios_fii_papel_buffett(dados, catalogo),
        *criterios_fii_tijolo_buffett(dados, catalogo),
    )

def _separar_dimensoes(
    criterios: Sequence[ResultadoCriterio],
) -> tuple[tuple[ResultadoCriterio, ...], tuple[ResultadoCriterio, ...]]:
    """Separa critérios de Qualidade e Preço preservando a ordem."""
    qualidade = tuple(c for c in criterios if c.dimensao is Dimensao.QUALIDADE)
    preco = tuple(c for c in criterios if c.dimensao is Dimensao.PRECO)
    return qualidade, preco
