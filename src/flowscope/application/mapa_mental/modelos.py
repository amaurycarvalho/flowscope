"""Modelos de apoio do pipeline investigativo do mapa mental."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    Evidencia,
    MapaMental,
)


@dataclass(frozen=True)
class FonteColetada:
    """Fonte em cache pronta para análise (documento ou notícia)."""

    chave: str
    tipo: str
    titulo: str
    caminho: str
    data: str
    hash: str
    conteudo: str

    @property
    def id_fonte(self: FonteColetada) -> str:
        """Identificador da fonte usado nas evidências."""
        return self.chave


@dataclass(frozen=True)
class PerguntaInvestigacao:
    """Pergunta estruturada produzida pelo Questionador."""

    id: str
    dimensao: str
    pergunta: str
    motivo: str = ""


@dataclass(frozen=True)
class RespostaInvestigacao:
    """Resposta do Respondedor antes de virar unidade de investigação."""

    pergunta: str
    resposta: str
    classificacao: Classificacao = Classificacao.INTERPRETACAO
    certeza: Certeza = Certeza.PROVAVEL
    evidencias: tuple[Evidencia, ...] = field(default_factory=tuple)
    lacunas: tuple[str, ...] = field(default_factory=tuple)
    novas_perguntas: tuple[str, ...] = field(default_factory=tuple)


class StatusMapa(str, Enum):
    """Desfecho de uma solicitação de atualização do mapa mental."""

    ATUALIZADO = "atualizado"
    JA_ATUALIZADO = "ja_atualizado"
    SEM_FONTES = "sem_fontes"
    FALHA = "falha"
    CANCELADO = "cancelado"
    SEM_IA = "sem_ia"


@dataclass(frozen=True)
class ResultadoMapa:
    """Resultado da execução de atualização do mapa de um ticker."""

    ticker: str
    status: StatusMapa
    mapa: MapaMental | None = None
    detalhe: str = ""

    @property
    def sucesso(self: ResultadoMapa) -> bool:
        """Indica se o resultado deixou o mapa disponível/atualizado."""
        return self.status in (StatusMapa.ATUALIZADO, StatusMapa.JA_ATUALIZADO)


def agora_iso() -> str:
    """Retorna o instante atual em ISO 8601 UTC, sem microssegundos."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
