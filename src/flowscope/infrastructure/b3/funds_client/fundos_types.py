"""Tipos de resultado da listagem e resolução de fundos da B3."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ListagemFundos:
    """Resultado da listagem de fundos, com indicador de completude."""

    fundos: list[dict] = field(default_factory=list)
    completa: bool = False
    total_records: int = 0


@dataclass(frozen=True)
class ResolucaoCandidato:
    """Candidato selecionado e se a listagem que o originou estava completa."""

    candidato: dict | None
    completa: bool
    tipo_fund: str | None = None


__all__ = ["ListagemFundos", "ResolucaoCandidato"]
