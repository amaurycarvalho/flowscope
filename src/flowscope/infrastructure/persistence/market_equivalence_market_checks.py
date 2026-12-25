"""Verificações de equivalência de short interest e proventos."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from flowscope.domain.market import ProventoRegistro
from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.market_equivalence_common import (
    _comparar_proventos_esperados,
    _hash_provento,
    _ler_json,
)
from flowscope.infrastructure.persistence.market_equivalence_quote_helpers import (
    _data_emprestimo,
    _saldos_divergem,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _EMPRESTIMO_NO_NOME,
)
from flowscope.infrastructure.persistence.market_repositories import MarketRepository


def checks_short_interest(
    repo: MarketRepository, root: Path
) -> list[EquivalenceCheck]:
    """Verifica mapas legados de ações alugadas e campos nulos."""
    files = sorted(
        path
        for path in root.glob("b3_emprestimos_*.json")
        if _EMPRESTIMO_NO_NOME.match(path.name)
    )
    if not files:
        return []
    falhas: list[str] = []
    for path in files:
        falhas.extend(_falhas_short_interest(repo, path))
    return [
        EquivalenceCheck("short_interest", not falhas, "; ".join(falhas[:5]))
    ]


def _falhas_short_interest(
    repo: MarketRepository, path: Path
) -> list[str]:
    """Valida um arquivo diário de short interest."""
    dados = _ler_json(path)
    if dados is None:
        return [f"{path.name}: JSON inválido"]
    data_ref = _data_emprestimo(path)
    mapa_legado = dados.get("data")
    if data_ref is None or not isinstance(mapa_legado, dict):
        return [f"{path.name}: formato inválido"]
    mapa_banco = repo.obter_mapa(data_ref)
    falhas: list[str] = []
    if _saldos_divergem(mapa_legado, mapa_banco):
        falhas.append(f"{data_ref.isoformat()}: saldos divergentes")
    if _tem_enriquecimento(mapa_banco):
        falhas.append(f"{data_ref.isoformat()}: campo enriquecido inventado")
    return falhas


def _tem_enriquecimento(mapa: Mapping[str, object]) -> bool:
    """Indica se algum saldo legado recebeu campo enriquecido."""
    return any(
        getattr(registro, "isin", None)
        or getattr(registro, "empresa", None)
        or getattr(registro, "tipo", None)
        for registro in mapa.values()
    )


def check_proventos(
    repo: MarketRepository,
    proventos_esperados: Mapping[str, Sequence[Mapping[str, object]]]
    | None,
) -> EquivalenceCheck:
    """Verifica proventos representativos e sua chave/deduplicação."""
    if proventos_esperados is not None:
        falhas = _comparar_proventos_esperados(repo, proventos_esperados)
        return EquivalenceCheck(
            "proventos_representativos", not falhas, "; ".join(falhas[:5])
        )
    falhas = _proventos_consistentes(repo)
    return EquivalenceCheck(
        "proventos_consistentes", not falhas, "; ".join(falhas[:5])
    )


def _proventos_consistentes(repo: MarketRepository) -> list[str]:
    """Confirma chave única, evidência e hash dos proventos existentes."""
    chaves: set[str] = set()
    falhas: list[str] = []
    for ticker in _listar_tickers_proventos(repo):
        for provento in repo.obter_proventos(ticker):
            falhas.extend(_falhas_provento(provento, chaves))
            chaves.add(provento.chave_natural)
    return falhas


def _falhas_provento(
    provento: ProventoRegistro, chaves: set[str]
) -> list[str]:
    """Valida um provento individual contra chave, evidência e hash."""
    falhas: list[str] = []
    if provento.chave_natural in chaves:
        falhas.append(f"{provento.ticker}: chave duplicada")
    if not provento.evidencias:
        falhas.append(f"{provento.ticker}: provento sem evidência")
    if _hash_provento(provento) != provento.hash_conteudo:
        falhas.append(f"{provento.ticker}: hash de provento divergente")
    return falhas


def _listar_tickers_proventos(repo: MarketRepository) -> list[str]:
    """Lista tickers com proventos persistidos via consulta direta."""
    from flowscope.infrastructure.persistence.database import DatabaseManager

    manager = getattr(repo, "_manager", None)
    if not isinstance(manager, DatabaseManager):
        return []
    with manager.connection() as conn:
        linhas = conn.execute(
            "SELECT DISTINCT a.valor FROM provento p "
            "JOIN instrumento_alias a ON a.instrumento_id = p.instrumento_id "
            "AND a.tipo = 'ticker' AND a.vigente_ate IS NULL"
        ).fetchall()
    return [str(linha[0]) for linha in linhas]


__all__ = ["check_proventos", "checks_short_interest"]
