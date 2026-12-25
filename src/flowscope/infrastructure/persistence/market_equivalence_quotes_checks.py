"""Verificações de equivalência de cotações e carteiras de índice."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from flowscope.domain.entities import TradeDay
from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.market_equivalence_common import (
    _ler_json,
)
from flowscope.infrastructure.persistence.market_equivalence_quote_helpers import (
    _csvs_legados,
    _trades_divergentes,
    _trades_legados,
)
from flowscope.infrastructure.persistence.market_repositories import MarketRepository


def checks_cotacoes(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica contagem, datas, tickers e valores das cotações."""
    files = _csvs_legados(root)
    if not files:
        return []
    legado, falhas_leitura = _trades_legados(files)
    checks = _checks_cotacoes_comparados(repo, legado)
    if falhas_leitura:
        checks.append(
            EquivalenceCheck(
                "cotacoes_leitura",
                True,
                "arquivos inválidos preservados e não importados: "
                + "; ".join(falhas_leitura),
            )
        )
    return checks

def _checks_cotacoes_comparados(
    repo: MarketRepository, legado: Sequence[TradeDay]
) -> list[EquivalenceCheck]:
    """Compara as cotações legadas com as persistidas."""
    datas_legado = sorted({trade.date for trade in legado})
    datas_banco = sorted(repo.datas_disponiveis())
    tickers_legado = sorted({trade.ticker.value for trade in legado})
    banco = _trades_por_chave(repo, datas_legado)
    tickers_banco = sorted({trade.ticker.value for trade in banco.values()})
    divergentes = _trades_divergentes(legado, banco)
    return [
        EquivalenceCheck(
            "cotacoes_contagem",
            len(legado) == len(banco),
            f"legado={len(legado)} banco={len(banco)}",
        ),
        EquivalenceCheck(
            "cotacoes_datas",
            datas_legado == datas_banco,
            f"legado={len(datas_legado)} banco={len(datas_banco)}",
        ),
        EquivalenceCheck(
            "cotacoes_tickers",
            tickers_legado == tickers_banco,
            f"legado={len(tickers_legado)} banco={len(tickers_banco)}",
        ),
        EquivalenceCheck(
            "cotacoes_valores", not divergentes, "; ".join(divergentes[:5])
        ),
    ]

def _trades_por_chave(
    repo: MarketRepository, datas: Sequence[date]
) -> dict[tuple[date, str, str], TradeDay]:
    """Indexa cotações do banco pelas datas legadas."""
    if not datas:
        return {}
    trades = repo.obter_cotacoes(min(datas), max(datas))
    return {
        (trade.date, trade.ticker.value, trade.segment): trade for trade in trades
    }

def checks_carteiras(repo: MarketRepository, root: Path) -> list[EquivalenceCheck]:
    """Verifica composição e instante observado das carteiras legadas."""
    files = sorted(root.glob("portfolio_*.json"))
    if not files:
        return []
    falhas: list[str] = []
    for path in files:
        falhas.extend(_falhas_carteira(repo, path))
    return [EquivalenceCheck("carteiras", not falhas, "; ".join(falhas[:5]))]

def _falhas_carteira(repo: MarketRepository, path: Path) -> list[str]:
    """Valida um arquivo de carteira legada."""
    dados = _ler_json(path)
    if dados is None:
        return [f"{path.name}: JSON inválido"]
    indice = str(dados.get("index") or path.stem.removeprefix("portfolio_"))
    tickers = dados.get("tickers")
    if not isinstance(tickers, list):
        return [f"{indice}: carteira sem tickers"]
    snapshot = repo.obter_snapshot_carteira(indice)
    if snapshot is None:
        return [f"{indice}: snapshot ausente"]
    falhas: list[str] = []
    esperado = [str(item).strip().upper() for item in tickers]
    if [item.ticker for item in snapshot.itens] != esperado:
        falhas.append(f"{indice}: composição divergente")
    if snapshot.data_referencia is not None:
        falhas.append(f"{indice}: data_referencia inferida")
    return falhas
