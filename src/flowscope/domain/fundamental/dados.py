"""Pacote normalizado de dados de entrada para a avaliação fundamentalista."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from flowscope.domain.fundamental.classificacao_fundamental import (
    classificar_economica,
    normalizar_composicao_fiagro,
)
from flowscope.domain.fundamental.dados_fundo import DadosFundo
from flowscope.domain.fundamental.dados_metodos import DadosMetodos


@dataclass(frozen=True)
class DadosAvaliacao(DadosFundo, DadosMetodos):
    """Dados normalizados e fontes necessários à avaliação de um ativo."""

    exposicao_cambial: Decimal | None = None
    proporcao_bdr: Decimal | None = None
    jurisdicao: Decimal | None = None
    governanca_bdr: Decimal | None = None
    liquidez_bdr: Decimal | None = None
    qualidade_informacao: Decimal | None = None
    classificacao_economica: str | None = None
    fontes: tuple[str, ...] = ()
    data_fontes: Mapping[str, date] = field(default_factory=dict)
    limitacoes: tuple[str, ...] = ()
    extras: Mapping[str, object] = field(default_factory=dict)


__all__ = [
    "DadosAvaliacao",
    "classificar_economica",
    "normalizar_composicao_fiagro",
]
