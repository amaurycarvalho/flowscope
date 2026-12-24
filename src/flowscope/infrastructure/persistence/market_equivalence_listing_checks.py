"""Verificações de equivalência de listagens de fundos e séries de índice."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.market_equivalence_common import (
    _ler_json,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _itens_listagem_legado,
    _tipo_listagem,
)
from flowscope.infrastructure.persistence.market_repositories import MarketRepository


def checks_listagens(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica listagens completas de fundos importadas."""
    files = sorted(root.glob("fundos_listados_*.json"))
    if not files:
        return []
    falhas: list[str] = []
    completas = _completas_por_tipo(files, falhas)
    for tipo, paths in completas.items():
        falhas.extend(_falhas_listagem(repo, tipo, paths[-1]))
    return [
        EquivalenceCheck("listagem_fundos", not falhas, "; ".join(falhas[:5]))
    ]

def _completas_por_tipo(
    files: Sequence[Path], falhas: list[str]
) -> dict[str, list[Path]]:
    """Agrupa arquivos de listagem completa por tipo."""
    completas: dict[str, list[Path]] = {}
    for path in files:
        dados = _ler_json(path)
        if dados is None:
            falhas.append(f"{path.name}: JSON inválido")
            continue
        resultados = dados.get("results")
        total = int(dados.get("total_records") or 0)
        if isinstance(resultados, list) and len(resultados) == total:
            completas.setdefault(_tipo_listagem(path), []).append(path)
    return completas

def _falhas_listagem(repo: MarketRepository, tipo: str, path: Path) -> list[str]:
    """Compara a listagem completa mais recente com a vigente no banco."""
    dados = _ler_json(path) or {}
    itens = _itens_listagem_legado(dados.get("results") or [])
    vigente = repo.obter_listagem_vigente(tipo)
    if vigente is None:
        return [f"{tipo}: listagem completa ausente"]
    falhas: list[str] = []
    if [(i.acronym, i.id_primario) for i in vigente.itens] != [
        (i.acronym, i.id_primario) for i in itens
    ]:
        falhas.append(f"{tipo}: itens divergentes")
    if vigente.total_records != int(dados.get("total_records") or len(itens)):
        falhas.append(f"{tipo}: total_records divergente")
    return falhas

def checks_indices(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica séries históricas de fechamento por índice/ano."""
    files = sorted(root.glob("index_history_*.json"))
    if not files:
        return []
    falhas: list[str] = []
    for path in files:
        falhas.extend(_falhas_indice(repo, path))
    return [
        EquivalenceCheck("indices_fechamentos", not falhas, "; ".join(falhas[:5]))
    ]

def _falhas_indice(repo: MarketRepository, path: Path) -> list[str]:
    """Valida um arquivo de série histórica de índice."""
    from flowscope.infrastructure.b3.index_history_cache import (
        closes_from_values as _closes_from_values,
    )
    from flowscope.infrastructure.persistence.market_equivalence_quote_helpers import (
        _indice_do_historico,
        _series_iguais,
    )

    dados = _ler_json(path)
    if dados is None:
        return [f"{path.name}: JSON inválido"]
    indice = _indice_do_historico(path, dados)
    esperado = _closes_from_values(dados.get("values"))
    if not indice or not esperado:
        return [f"{path.name}: série vazia/inválida"]
    inicio = date(esperado[0].date.year, 1, 1)
    fim = date(esperado[-1].date.year, 12, 31)
    atual = repo.obter_fechamentos(indice, inicio, fim)
    if not _series_iguais(esperado, atual):
        return [f"{indice}: esperado={len(esperado)} atual={len(atual)}"]
    return []

