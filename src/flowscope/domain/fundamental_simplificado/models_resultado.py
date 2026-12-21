"""Resultados agregados e avaliação auditável simplificada."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from flowscope.domain.fundamental.models_base import (
    Bloqueio,
    Dimensao,
    EstadoCriterio,
    Filosofia,
    Recomendacao,
    ResultadoCriterio,
)
from flowscope.domain.fundamental_simplificado.models_dados import (
    PERFIL_SIMPLIFICADO,
    SCHEMA_SIMPLIFICADO,
    PendenciaEssencial,
)


@dataclass(frozen=True)
class DimensaoResultadoSimplificada:
    """Resultado agregado de uma dimensão no perfil simplificado."""

    dimensao: Dimensao
    pontuacao: Decimal | None
    classificacao: str | None
    cobertura: Decimal
    conclusiva: bool
    criterios: tuple[ResultadoCriterio, ...] = field(default_factory=tuple)
    motivo: str = ""

    @property
    def avaliados(self: DimensaoResultadoSimplificada) -> tuple[ResultadoCriterio, ...]:
        """Critérios que compõem a pontuação."""
        return tuple(c for c in self.criterios if c.avaliado)

    @property
    def nao_aplicaveis(self: DimensaoResultadoSimplificada) -> tuple[ResultadoCriterio, ...]:
        """Critérios excluídos do cálculo por não aplicabilidade."""
        return tuple(
            c for c in self.criterios if c.estado is EstadoCriterio.NAO_APLICAVEL
        )

    @property
    def sem_dados(self: DimensaoResultadoSimplificada) -> tuple[ResultadoCriterio, ...]:
        """Critérios sem dados, desatualizados ou conflitantes."""
        return tuple(
            c
            for c in self.criterios
            if c.estado
            in (
                EstadoCriterio.SEM_DADOS,
                EstadoCriterio.DESATUALIZADO,
                EstadoCriterio.CONFLITANTE,
            )
        )

    @property
    def reprovados(self: DimensaoResultadoSimplificada) -> tuple[ResultadoCriterio, ...]:
        """Critérios explicitamente reprovados."""
        return tuple(
            c for c in self.criterios if c.estado is EstadoCriterio.REPROVADO
        )


@dataclass(frozen=True)
class ResultadoFilosofiaSimplificado:
    """Avaliação independente de uma filosofia no perfil simplificado."""

    filosofia: Filosofia
    recomendacao: Recomendacao
    confianca: str
    dimensoes: tuple[DimensaoResultadoSimplificada, ...] = field(default_factory=tuple)
    bloqueios: tuple[Bloqueio, ...] = field(default_factory=tuple)
    pendencias_essenciais: tuple[PendenciaEssencial, ...] = field(default_factory=tuple)
    aproximacoes: tuple[str, ...] = field(default_factory=tuple)
    limitacoes: tuple[str, ...] = field(default_factory=tuple)
    interpretacao: str = ""
    motivo_inconclusivo: str = ""

    def dimensao(
        self: ResultadoFilosofiaSimplificado, dimensao: Dimensao
    ) -> DimensaoResultadoSimplificada | None:
        """Retorna o resultado da dimensão informada, se presente."""
        return next((d for d in self.dimensoes if d.dimensao is dimensao), None)

    @property
    def qualidade(self: ResultadoFilosofiaSimplificado) -> DimensaoResultadoSimplificada | None:
        """Resultado da dimensão Qualidade."""
        return self.dimensao(Dimensao.QUALIDADE)

    @property
    def preco(self: ResultadoFilosofiaSimplificado) -> DimensaoResultadoSimplificada | None:
        """Resultado da dimensão Preço."""
        return self.dimensao(Dimensao.PRECO)

    @property
    def bloqueios_confirmados(self: ResultadoFilosofiaSimplificado) -> tuple[Bloqueio, ...]:
        """Bloqueios críticos confirmados."""
        return tuple(
            b for b in self.bloqueios if b.aplicavel and b.confirmado and b.critico
        )


@dataclass(frozen=True)
class AvaliacaoSimplificada:
    """Resultado versionado e auditável do perfil ``GB_SIMPLE_V1``."""

    ticker: str
    classe: str
    subtipo: str
    perfil: str = PERFIL_SIMPLIFICADO
    setor: str | None = None
    subsetor: str | None = None
    data_referencia: date | None = None
    data_avaliacao: datetime | None = None
    preco_referencia: Decimal | None = None
    execution_id: str = ""
    hash_entradas: str = ""
    config_fingerprint: str = ""
    entradas: Mapping[str, Any] = field(default_factory=dict)
    fontes: tuple[str, ...] = field(default_factory=tuple)
    resultado_graham: ResultadoFilosofiaSimplificado | None = None
    resultado_buffett: ResultadoFilosofiaSimplificado | None = None
    limitacoes: tuple[str, ...] = field(default_factory=tuple)
    aproximacoes: tuple[str, ...] = field(default_factory=tuple)
    pendencias_essenciais: tuple[PendenciaEssencial, ...] = field(default_factory=tuple)
    schema_version: str = SCHEMA_SIMPLIFICADO
    created_at: datetime | None = None

    @property
    def resultado_por_filosofia(
        self: AvaliacaoSimplificada,
    ) -> dict[Filosofia, ResultadoFilosofiaSimplificado | None]:
        """Indexa os resultados pelas duas filosofias independentes."""
        return {
            Filosofia.GRAHAM: self.resultado_graham,
            Filosofia.BUFFETT: self.resultado_buffett,
        }

    def recomendacao(
        self: AvaliacaoSimplificada, filosofia: Filosofia
    ) -> Recomendacao | None:
        """Retorna a recomendação da filosofia, ou ``None`` sem avaliação."""
        alvo = self.resultado_por_filosofia.get(filosofia)
        return alvo.recomendacao if alvo is not None else None


__all__ = [
    "AvaliacaoSimplificada",
    "DimensaoResultadoSimplificada",
    "ResultadoFilosofiaSimplificado",
]
