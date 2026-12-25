"""Adaptadores SQLite e gate de fonte ativa do mapa mental e das qualitativas.

O gate seleciona o store legado antes do cutover e somente o repositório
SQLite depois dele, sem dual-write e sem ler arquivos legados como fonte de
verdade quando a fonte ativa é SQLite.
"""

from __future__ import annotations

from pathlib import Path

from flowscope.application.fundamental.qualitative import (
    QualitativeEvaluationProvider,
)
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.domain.fundamental.qualitative import AvaliacaoQualitativaIA
from flowscope.domain.mapa_mental import MapaMental
from flowscope.domain.persistence import (
    DOMINIO_AVALIACOES_QUALITATIVAS,
    DOMINIO_MAPA_MENTAL,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)
from flowscope.infrastructure.persistence.qualitativas_repository import (
    QualitativeEvaluationRepository,
)


class SQLiteMindMapStore:
    """Adaptador SQLite da porta ``MindMapStore``."""

    def __init__(
        self: SQLiteMindMapStore, repo: MindMapRepository
    ) -> None:
        """Recebe o repositório canônico do mapa mental."""
        self._repo = repo

    def obter(self: SQLiteMindMapStore, ticker: str) -> MapaMental | None:
        """Retorna o mapa persistido do ticker, ou ``None`` se ausente/inválido."""
        return self._repo.obter(ticker)

    def salvar(self: SQLiteMindMapStore, mapa: MapaMental) -> None:
        """Grava o mapa somente no repositório SQLite."""
        self._repo.salvar(mapa)

    def tickers(self: SQLiteMindMapStore) -> list[str]:
        """Lista tickers com mapa válido persistido."""
        return self._repo.tickers()

    def paths(self: SQLiteMindMapStore) -> list[Path]:
        """Retorna lista vazia: SQLite não possui arquivos de mapa."""
        return self._repo.paths()

    def caminho(self: SQLiteMindMapStore, ticker: str) -> Path:
        """Retorna um caminho lógico sintético, sem tocar o legado."""
        return self._repo.caminho(ticker)

    def tokens_estado(self: SQLiteMindMapStore) -> list[tuple[str, str]]:
        """Retorna tokens determinísticos ``(ticker, hash_conteudo)``."""
        return self._repo.tokens_estado()


class GatedMindMapStore:
    """Cumpre ``MindMapStore`` selecionando a fonte ativa do domínio."""

    def __init__(
        self: GatedMindMapStore,
        *,
        gate: object,
        legacy: MindMapStore,
        sqlite: MindMapStore,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o adaptador SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def obter(self: GatedMindMapStore, ticker: str) -> MapaMental | None:
        """Consulta o mapa na fonte ativa."""
        return self._ativo().obter(ticker)

    def salvar(self: GatedMindMapStore, mapa: MapaMental) -> None:
        """Grava o mapa somente na fonte ativa."""
        self._ativo().salvar(mapa)

    def tickers(self: GatedMindMapStore) -> list[str]:
        """Lista tickers com mapa válido na fonte ativa."""
        return list(self._ativo().tickers())

    def paths(self: GatedMindMapStore) -> list[Path]:
        """Retorna os caminhos de arquivo da fonte ativa."""
        return list(self._ativo().paths())

    def caminho(self: GatedMindMapStore, ticker: str) -> Path:
        """Retorna o caminho lógico do ticker na fonte ativa."""
        return self._ativo().caminho(ticker)

    def tokens_estado(self: GatedMindMapStore) -> list[tuple[str, str]]:
        """Retorna os tokens de estado da fonte ativa."""
        return list(self._ativo().tokens_estado())

    def _ativo(self: GatedMindMapStore) -> MindMapStore:
        """Seleciona o store correspondente à fonte ativa do domínio."""
        if _fonte_sqlite(self._gate, DOMINIO_MAPA_MENTAL):
            return self._sqlite
        return self._legacy


class SQLiteQualitativeEvaluationStore:
    """Adaptador SQLite da porta ``QualitativeEvaluationProvider``."""

    def __init__(
        self: SQLiteQualitativeEvaluationStore,
        repo: QualitativeEvaluationRepository,
    ) -> None:
        """Recebe o repositório canônico das avaliações qualitativas."""
        self._repo = repo

    def obter_avaliacao(
        self: SQLiteQualitativeEvaluationStore, ticker: str, criterio: str
    ) -> AvaliacaoQualitativaIA | None:
        """Retorna a avaliação persistida ou ``None`` sem registro válido."""
        return self._repo.obter_avaliacao(ticker, criterio)

    def salvar(
        self: SQLiteQualitativeEvaluationStore,
        ticker: str,
        avaliacao: AvaliacaoQualitativaIA,
    ) -> str:
        """Grava a avaliação somente no repositório SQLite."""
        return self._repo.salvar(ticker, avaliacao)


class GatedQualitativeEvaluationStore:
    """Cumpre ``QualitativeEvaluationProvider`` selecionando a fonte ativa."""

    def __init__(
        self: GatedQualitativeEvaluationStore,
        *,
        gate: object,
        legacy: QualitativeEvaluationProvider,
        sqlite: QualitativeEvaluationProvider,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o adaptador SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def obter_avaliacao(
        self: GatedQualitativeEvaluationStore, ticker: str, criterio: str
    ) -> AvaliacaoQualitativaIA | None:
        """Consulta a avaliação na fonte ativa."""
        return self._ativo().obter_avaliacao(ticker, criterio)

    def salvar(
        self: GatedQualitativeEvaluationStore,
        ticker: str,
        avaliacao: AvaliacaoQualitativaIA,
    ) -> str:
        """Grava a avaliação somente na fonte ativa."""
        ativo = self._ativo()
        salvar = getattr(ativo, "salvar", None)
        if not callable(salvar):
            raise TypeError("Fonte ativa não suporta escrita qualitativa")
        return salvar(ticker, avaliacao)

    def _ativo(
        self: GatedQualitativeEvaluationStore,
    ) -> QualitativeEvaluationProvider:
        """Seleciona o store correspondente à fonte ativa do domínio."""
        if _fonte_sqlite(self._gate, DOMINIO_AVALIACOES_QUALITATIVAS):
            return self._sqlite
        return self._legacy


def _fonte_sqlite(gate: object, dominio: str) -> bool:
    """Indica se o domínio está com fonte ativa SQLite no gate."""
    return bool(
        gate.active_source(dominio) == "sqlite"  # type: ignore[attr-defined]
    )


__all__ = [
    "GatedMindMapStore",
    "GatedQualitativeEvaluationStore",
    "SQLiteMindMapStore",
    "SQLiteQualitativeEvaluationStore",
]
