"""Parâmetros, catálogo e resultado versionado da avaliação."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from flowscope.domain.fundamental.models_base import (
    Dimensao,
    Filosofia,
    Recomendacao,
)
from flowscope.domain.fundamental.models_resultado import ResultadoFilosofia


@dataclass(frozen=True)
class ParametrosGB:
    """Parâmetros versionados do motor Graham/Buffett."""

    versao: str
    cobertura_minima_ponderada: Decimal = Decimal("0.75")
    cobertura_minima_confianca_alta: Decimal = Decimal("0.75")
    faixas: tuple[tuple[str, Decimal], ...] = (
        ("Excelente", Decimal(90)),
        ("Muito bom", Decimal(75)),
        ("Bom", Decimal(60)),
        ("Fraco", Decimal(40)),
        ("Muito fraco", Decimal(0)),
    )
    qualidade_minima_graham: Decimal = Decimal(60)
    qualidade_minima_buffett: Decimal = Decimal(75)
    preco_minimo_graham: Decimal = Decimal(75)
    preco_minimo_buffett: Decimal = Decimal(75)
    preco_excepcional_graham: Decimal = Decimal(90)
    teto_pl_graham: Decimal = Decimal(15)
    teto_pvp_graham: Decimal = Decimal("1.5")
    margem_seguranca_excelente: Decimal = Decimal("0.30")
    divida_liquida_pl_maxima: Decimal = Decimal("1.5")
    divida_liquida_ebitda_maxima: Decimal = Decimal("4.0")
    ltv_maximo: Decimal = Decimal("0.80")
    concentracao_maxima: Decimal = Decimal("0.50")

    def fingerprint(self: "ParametrosGB") -> str:
        """Calcula uma impressão digital determinística dos parâmetros."""
        partes = [
            self.versao,
            str(self.cobertura_minima_ponderada),
            str(self.cobertura_minima_confianca_alta),
            repr(self.faixas),
            str(self.qualidade_minima_graham),
            str(self.qualidade_minima_buffett),
            str(self.preco_minimo_graham),
            str(self.preco_minimo_buffett),
            str(self.preco_excepcional_graham),
            str(self.teto_pl_graham),
            str(self.teto_pvp_graham),
            str(self.margem_seguranca_excelente),
            str(self.divida_liquida_pl_maxima),
            str(self.divida_liquida_ebitda_maxima),
            str(self.ltv_maximo),
            str(self.concentracao_maxima),
        ]
        return "|".join(partes)


@dataclass(frozen=True)
class CriterioDefinicao:
    """Definição versionada de um critério do catálogo."""

    id: str
    nome: str
    filosofia: Filosofia
    dimensao: Dimensao
    peso: Decimal
    critico: bool
    formula: str
    justificativa: str
    pontos: tuple[tuple[Decimal, Decimal], ...] = field(default_factory=tuple)
    classes: tuple[str, ...] = field(default_factory=tuple)
    versao: str = "GB_CRITERIA_V1"


@dataclass(frozen=True)
class ResultadoAvaliacao:
    """Resultado versionado e auditável de uma execução do motor."""

    ticker: str
    classe: str
    subtipo: str
    setor: str | None = None
    data_referencia: date | None = None
    preco_referencia: Decimal | None = None
    criteria_version: str = "GB_CRITERIA_V2"
    parameters_version: str = "GB_PARAMS_V2"
    valuation_version: str = "GB_VALUATION_V1"
    engine_version: str = "GB_ENGINE_V1"
    hash_entradas: str = ""
    hash_dados_financeiros: str = ""
    hash_evidencias_qualitativas: str = ""
    entradas: dict[str, Any] = field(default_factory=dict)
    fontes: tuple[str, ...] = field(default_factory=tuple)
    resultado_graham: ResultadoFilosofia | None = None
    resultado_buffett: ResultadoFilosofia | None = None
    limitacoes: tuple[str, ...] = field(default_factory=tuple)
    execution_id: str = ""
    created_at: datetime | None = None
    schema_version: int = 1

    @property
    def resultado_por_filosofia(self: "ResultadoAvaliacao") -> dict[Filosofia, ResultadoFilosofia | None]:
        """Indexa os resultados pelas duas filosofias independentes."""
        return {
            Filosofia.GRAHAM: self.resultado_graham,
            Filosofia.BUFFETT: self.resultado_buffett,
        }

    def recomendacao(self: "ResultadoAvaliacao", filosofia: Filosofia) -> Recomendacao | None:
        """Retorna a recomendação da filosofia, ou ``None`` sem avaliação."""
        resultado = self.resultado_por_filosofia.get(filosofia)
        return resultado.recomendacao if resultado is not None else None

    @property
    def entradas_ordenadas(self: "ResultadoAvaliacao") -> dict[str, Any]:
        """Retorna as entradas com chaves ordenadas para hashing estável."""
        return {str(chave): self.entradas[chave] for chave in sorted(self.entradas)}
