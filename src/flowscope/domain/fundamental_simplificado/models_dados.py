"""Dados de entrada e pendências do perfil simplificado."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

PERFIL_SIMPLIFICADO = "gb_simple_v1"
SCHEMA_SIMPLIFICADO = "GB_SIMPLE_RESULT_V1"


@dataclass(frozen=True)
class DadosSimplificado:
    """Pacote de entrada próprio do perfil simplificado."""

    ticker: str
    classe: str = "ACAO"
    subtipo: str = ""
    setor: str | None = None
    subsetor: str | None = None
    segmento: str | None = None
    classe_economica: str | None = None
    data_referencia: date | None = None
    preco: Decimal | None = None
    pl: Decimal | None = None
    pvp: Decimal | None = None
    dy: Decimal | None = None
    lpa: Decimal | None = None
    vpa: Decimal | None = None
    roe: Decimal | None = None
    roic: Decimal | None = None
    liquidez_corrente: Decimal | None = None
    div_bruta_pl: Decimal | None = None
    div_liquida_pl: Decimal | None = None
    div_liquida_ebitda: Decimal | None = None
    margem_operacional: Decimal | None = None
    margem_liquida: Decimal | None = None
    ebit: Decimal | None = None
    receita: Decimal | None = None
    lucro_liquido: Decimal | None = None
    valor_mercado: Decimal | None = None
    volume_medio: Decimal | None = None
    patrimonio: Decimal | None = None
    cotas: Decimal | None = None
    dividendos_12m: Decimal | None = None
    ffo_12m: Decimal | None = None
    ffo_receita_12m: Decimal | None = None
    p_ffo: Decimal | None = None
    cap_rate: Decimal | None = None
    vacancia_media: Decimal | None = None
    qtd_imoveis: int | None = None
    nav_ajustado: Decimal | None = None
    fontes: tuple[str, ...] = ()
    limitacoes: tuple[str, ...] = ()
    aproximacoes: tuple[str, ...] = ()
    extras: Mapping[str, object] = field(default_factory=dict)

    @property
    def classe_normalizada(self: DadosSimplificado) -> str:
        """Retorna a classe em maiúsculas, com ``DESCONHECIDO`` como fallback."""
        return (self.classe or "DESCONHECIDO").strip().upper()

    @property
    def sub_tipo(self: DadosSimplificado) -> str:
        """Retorna o subtipo normalizado em minúsculas."""
        return (self.subtipo or "").strip().lower()


@dataclass(frozen=True)
class PendenciaEssencial:
    """Pendência essencial que impede ou limita a conclusão."""

    id: str
    descricao: str
    impeditiva: bool = True
    limita_confianca: bool = True
    bloqueia_excelente: bool = True
    efeito: str = "Inconclusivo"


__all__ = [
    "PERFIL_SIMPLIFICADO",
    "SCHEMA_SIMPLIFICADO",
    "DadosSimplificado",
    "PendenciaEssencial",
]
