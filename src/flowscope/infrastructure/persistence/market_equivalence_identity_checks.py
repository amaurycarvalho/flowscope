"""Verificações de equivalência de identidade e aliases de mercado."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.market_equivalence_common import (
    _identidade_equivalente,
    _ler_json,
)
from flowscope.infrastructure.persistence.market_repositories import MarketRepository


def checks_identidade(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica ``fund_identity`` campo a campo."""
    files = sorted((root / "fund_identity").glob("*.json"))
    if not files:
        return []
    falhas = _falhas_identidade(repo, files)
    return [EquivalenceCheck("identidade_fundos", not falhas, "; ".join(falhas[:5]))]

def _falhas_identidade(repo: MarketRepository, files: Sequence[Path]) -> list[str]:
    """Compara cada arquivo de identidade com o banco."""
    falhas: list[str] = []
    for path in files:
        dados = _ler_json(path)
        if dados is None:
            falhas.append(f"{path.name}: JSON inválido")
            continue
        ticker = str(dados.get("ticker") or path.stem).upper()
        persistido = repo.obter_identidade_fundo(ticker)
        if not _identidade_equivalente(dados, persistido):
            falhas.append(f"{ticker}: identidade divergente")
    return falhas

def checks_aliases(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica caches de resolução, classes e codeCVM."""
    checks: list[EquivalenceCheck] = []
    for nome, padrao, validador in (
        ("aliases_resolucao", "fund_resolution_*.json", _falhas_resolucoes),
        ("aliases_codecvm", "codecvm_*.json", _falhas_codecvms),
        ("aliases_classes", "fund_classes_*.json", _falhas_classes),
    ):
        files = sorted(root.glob(padrao))
        if files:
            falhas = validador(repo, files)
            checks.append(EquivalenceCheck(nome, not falhas, "; ".join(falhas[:5])))
    return checks

def _falhas_resolucoes(
    repo: MarketRepository, files: Sequence[Path]
) -> list[str]:
    """Confere se cada resolução positiva existe como identidade."""
    falhas: list[str] = []
    for path in files:
        dados = _ler_json(path)
        if dados is None:
            falhas.append(f"{path.name}: JSON inválido")
            continue
        falhas.extend(_falhas_resolucao(repo, path, dados))
    return falhas

def _falhas_resolucao(
    repo: MarketRepository, path: Path, dados: dict[str, object]
) -> list[str]:
    """Valida uma resolução individual."""
    ticker = path.stem.split("_")[-1].upper()
    candidato = dados.get("candidato")
    if not isinstance(candidato, dict):
        return []
    id_fnet = str(candidato.get("id") or dados.get("idFNET") or "")
    if not id_fnet:
        return []
    identidade = repo.obter_identidade_fundo(ticker)
    if identidade is None or identidade.id_fnet != id_fnet:
        return [f"{ticker}: idFNET divergente"]
    return []

def _falhas_codecvms(
    repo: MarketRepository, files: Sequence[Path]
) -> list[str]:
    """Confere aliases de codeCVM/ISIN/CNPJ de empresas listadas."""
    falhas: list[str] = []
    for path in files:
        falhas.extend(_falhas_codecvm(repo, path))
    return falhas

def _falhas_codecvm(repo: MarketRepository, path: Path) -> list[str]:
    """Valida aliases de um arquivo codeCVM."""
    dados = _ler_json(path)
    if dados is None:
        return [f"{path.name}: JSON inválido"]
    if not dados.get("encontrado"):
        return []
    ticker = path.stem.split("_")[-1].upper()
    falhas: list[str] = []
    for tipo, campo in (
        ("code_cvm", "codeCVM"),
        ("cnpj", "cnpj"),
        ("isin", "isin"),
        ("tipo_bdr", "typeBDR"),
    ):
        valor = dados.get(campo)
        if valor and repo.resolver_instrumento(tipo, str(valor)) is None:
            falhas.append(f"{ticker}: alias {tipo} ausente")
    return falhas

def _falhas_classes(repo: MarketRepository, files: Sequence[Path]) -> list[str]:
    """Confere idsFNET importados de ``fund_classes``."""
    falhas: list[str] = []
    for path in files:
        falhas.extend(_falhas_classe(repo, path))
    return falhas

def _falhas_classe(repo: MarketRepository, path: Path) -> list[str]:
    """Valida candidatos de um arquivo de classes."""
    dados = _ler_json(path)
    if dados is None:
        return [f"{path.name}: JSON inválido"]
    candidatos = dados.get("candidatos")
    if not isinstance(candidatos, list):
        return []
    falhas: list[str] = []
    for candidato in candidatos:
        if not isinstance(candidato, dict):
            continue
        id_fnet = candidato.get("id")
        if id_fnet and repo.resolver_instrumento("id_fnet", str(id_fnet)) is None:
            falhas.append(f"{path.name}: idFNET {id_fnet} ausente")
    return falhas
