"""Helpers de comparação de cotações, séries e short interest."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from flowscope.domain.entities import TradeDay
from flowscope.domain.index_history import IndexClose
from flowscope.infrastructure.b3.parser import ParseError, parse_csv
from flowscope.infrastructure.persistence.market_importer_common import (
    _DATA_NO_NOME,
)


def _csvs_legados(root: Path) -> list[Path]:
    """Lista CSVs diários ``AAAA-MM-DD.csv`` legados."""
    return [
        path
        for path in sorted(root.glob("*.csv"))
        if _DATA_NO_NOME.match(path.name)
    ]

def _trades_legados(
    files: Sequence[Path],
) -> tuple[list[TradeDay], list[str]]:
    """Interpreta os CSVs legados ou retorna falhas de leitura."""
    trades: list[TradeDay] = []
    falhas: list[str] = []
    for path in files:
        try:
            trades.extend(parse_csv(path.read_text(encoding="utf-8")))
        except (OSError, ParseError) as exc:
            falhas.append(f"{path.name}: {exc}")
    return trades, falhas

def _trades_divergentes(
    legado: Sequence[TradeDay],
    banco: Mapping[tuple[date, str, str], TradeDay],
) -> list[str]:
    """Compara todos os campos das cotações legadas com o banco."""
    divergentes: list[str] = []
    for trade in legado:
        chave = (trade.date, trade.ticker.value, trade.segment)
        atual = banco.get(chave)
        if atual is None or not _trade_igual(trade, atual):
            divergentes.append(f"{trade.date}/{trade.ticker.value}")
    return divergentes

def _trade_igual(a: TradeDay, b: TradeDay) -> bool:
    """Compara os campos normalizados de duas negociações."""
    return (
        a.min_price.value == b.min_price.value
        and a.max_price.value == b.max_price.value
        and a.avg_price.value == b.avg_price.value
        and a.last_price.value == b.last_price.value
        and a.trades_qty.value == b.trades_qty.value
        and a.fin_vol == b.fin_vol
        and a.fin_instr_qty == b.fin_instr_qty
    )

def _indice_do_historico(
    path: Path, dados: Mapping[str, object]
) -> str:
    """Extrai o índice da série legada."""
    return str(dados.get("index") or path.stem.split("_")[2]).upper()

def _series_iguais(
    esperado: Sequence[IndexClose], atual: Sequence[IndexClose]
) -> bool:
    """Compara listas de fechamentos por data e valor."""
    if len(esperado) != len(atual):
        return False
    return all(
        esquerda.date == direita.date and esquerda.close == direita.close
        for esquerda, direita in zip(esperado, atual, strict=True)
    )

def _data_emprestimo(path: Path) -> date | None:
    """Extrai a data de referência do nome do arquivo de empréstimos."""
    partes = path.stem.rsplit("_", 1)
    if len(partes) != 2:
        return None
    try:
        return date.fromisoformat(partes[1])
    except ValueError:
        return None

def _saldos_divergem(
    legado: Mapping[str, object], banco: Mapping[str, object]
) -> bool:
    """Compara mapas ticker→saldo do legado e do banco."""
    if len(legado) != len(banco):
        return True
    for ticker, valor in legado.items():
        registro = banco.get(str(ticker).strip().upper())
        if registro is None:
            return True
        try:
            esperado = int(str(valor))
        except ValueError:
            return True
        if int(getattr(registro, "acoes_alugadas", -1)) != esperado:
            return True
    return False
