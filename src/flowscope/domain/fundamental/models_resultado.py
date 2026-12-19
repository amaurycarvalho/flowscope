"""Resultados agregados de dimensões e filosofias."""

from dataclasses import dataclass, field
from decimal import Decimal

from flowscope.domain.fundamental.models_base import (
    Bloqueio,
    Dimensao,
    EstadoCriterio,
    Filosofia,
    Recomendacao,
    ResultadoCriterio,
)


@dataclass(frozen=True)


class DimensaoResultado:
    """Resultado agregado de uma dimensão de uma filosofia."""

    dimensao: Dimensao
    pontuacao: Decimal | None
    classificacao: str | None
    cobertura: Decimal
    conclusiva: bool
    criterios: tuple[ResultadoCriterio, ...] = field(default_factory=tuple)
    motivo: str = ""

    @property
    def avaliados(self: "DimensaoResultado") -> tuple[ResultadoCriterio, ...]:
        """Critérios que compõem a pontuação."""
        return tuple(c for c in self.criterios if c.avaliado)

    @property
    def nao_aplicaveis(self: "DimensaoResultado") -> tuple[ResultadoCriterio, ...]:
        """Critérios excluídos do cálculo por não aplicabilidade justificada."""
        return tuple(
            c for c in self.criterios if c.estado is EstadoCriterio.NAO_APLICAVEL
        )

    @property
    def sem_dados(self: "DimensaoResultado") -> tuple[ResultadoCriterio, ...]:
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
    def criticos_pendentes(self: "DimensaoResultado") -> tuple[ResultadoCriterio, ...]:
        """Critérios críticos aplicáveis sem avaliação conclusiva."""
        return tuple(
            c for c in self.criterios if c.critico and not c.avaliado
        )

@dataclass(frozen=True)


class ResultadoFilosofia:
    """Avaliação independente de uma filosofia."""

    filosofia: Filosofia
    recomendacao: Recomendacao
    dimensoes: tuple[DimensaoResultado, ...] = field(default_factory=tuple)
    bloqueios: tuple[Bloqueio, ...] = field(default_factory=tuple)
    interpretacao: str = ""
    limitacoes: tuple[str, ...] = field(default_factory=tuple)
    racional: str = ""
    confianca: str = ""

    def dimensao(self: "ResultadoFilosofia", dimensao: Dimensao) -> DimensaoResultado | None:
        """Retorna o resultado da dimensão informada, se presente."""
        return next((d for d in self.dimensoes if d.dimensao is dimensao), None)

    @property
    def qualidade(self: "ResultadoFilosofia") -> DimensaoResultado | None:
        """Resultado da dimensão Qualidade."""
        return self.dimensao(Dimensao.QUALIDADE)

    @property
    def preco(self: "ResultadoFilosofia") -> DimensaoResultado | None:
        """Resultado da dimensão Preço."""
        return self.dimensao(Dimensao.PRECO)

    @property
    def bloqueios_confirmados(self: "ResultadoFilosofia") -> tuple[Bloqueio, ...]:
        """Bloqueios aplicáveis e confirmados."""
        return tuple(
            b for b in self.bloqueios if b.aplicavel and b.confirmado and b.critico
        )
