"""Modelos básicos do domínio de avaliação fundamentalista."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any


class Filosofia(str, Enum):
    """Filosofia de investimento avaliada de forma independente."""

    GRAHAM = "Graham"
    BUFFETT = "Buffett"


class Dimensao(str, Enum):
    """Dimensão independente de avaliação."""

    QUALIDADE = "Qualidade"
    PRECO = "Preço"


class EstadoCriterio(str, Enum):
    """Estado explícito de um critério na avaliação."""

    AVALIADO = "AVALIADO"
    REPROVADO = "REPROVADO"
    NAO_APLICAVEL = "NAO_APLICAVEL"
    SEM_DADOS = "SEM_DADOS"
    DESATUALIZADO = "DESATUALIZADO"
    CONFLITANTE = "CONFLITANTE"


class Recomendacao(str, Enum):
    """Recomendações padronizadas do motor."""

    EXCELENTE = "Excelente oportunidade"
    OPORTUNIDADE = "Oportunidade"
    AGUARDAR = "Aguardar preço"
    EVITAR = "Evitar"
    INCONCLUSIVO = "Inconclusivo"


class ClasseEconomica(str, Enum):
    """Classificação econômica adicional de uma ação."""

    NAO_FINANCEIRA = "nao_financeira"
    BANCO = "banco"
    SEGURADORA = "seguradora"
    CICLICA = "ciclica"
    INTENSIVA_CAPITAL = "intensiva_capital"


class ComposicaoFiagro(str, Enum):
    """Composição predominante de um FIAGRO."""

    RECEBIVEIS = "recebiveis"
    IMOBILIARIO = "imobiliario"
    PARTICIPACOES = "participacoes"
    HIBRIDO = "hibrido"
    DESCONHECIDA = "desconhecida"


@dataclass(frozen=True)


class EvidenciaAvaliacao:
    """Evidência rastreável de um critério avaliado ou bloqueio."""

    criterio: str = ""
    formula: str = ""
    valor_observado: Any = None
    valor_normalizado: Decimal | None = None
    unidade: str = ""
    data_referencia: date | None = None
    fontes: tuple[str, ...] = field(default_factory=tuple)
    resultado_regra: str = ""
    detalhe: str = ""
    id_fonte: str = ""


@dataclass(frozen=True)


class ResultadoCriterio:
    """Resultado de um único critério de uma dimensão."""

    id: str
    nome: str
    dimensao: Dimensao
    peso: Decimal
    critico: bool
    estado: EstadoCriterio
    escore: Decimal | None = None
    evidencia: EvidenciaAvaliacao | None = None
    justificativa: str = ""

    def __post_init__(self: "ResultadoCriterio") -> None:
        """Impede ``NAO_APLICAVEL`` sem justificativa e valida o escore."""
        if self.estado is EstadoCriterio.NAO_APLICAVEL and not self.justificativa.strip():
            raise ValueError("Critério NAO_APLICAVEL exige justificativa")
        if self.escore is not None and not (Decimal(0) <= self.escore <= Decimal(100)):
            raise ValueError("Escore de critério deve estar entre 0 e 100")

    @property
    def avaliado(self: "ResultadoCriterio") -> bool:
        """Indica se o critério compõe a pontuação da dimensão."""
        return self.estado in (EstadoCriterio.AVALIADO, EstadoCriterio.REPROVADO)


@dataclass(frozen=True)


class Bloqueio:
    """Bloqueio avaliado independentemente da pontuação das dimensões."""

    id: str
    descricao: str
    confirmado: bool = False
    aplicavel: bool = True
    critico: bool = True
    efeito: Recomendacao = Recomendacao.EVITAR
    evidencia: EvidenciaAvaliacao | None = None
    justificativa: str = ""
    indicio: bool = False
