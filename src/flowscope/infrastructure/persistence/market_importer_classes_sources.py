"""Parsers legados de classes, codeCVM, carteiras e listagens."""

from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.persistence.import_framework import ImportRecord
from flowscope.infrastructure.persistence.market_importer_common import (
    _cnpj_do_trading_name,
    _indice_do_nome,
    _itens_listagem_legado,
    _ler_json,
    _observado_em,
    _relativo,
    _texto,
    _tipo_listagem,
)
from flowscope.infrastructure.persistence.paths import DataPaths


def registros_classes(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Retorna ``fund_classes_*.json`` em registros de identidade."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    candidatos = dados.get("candidatos")
    if not isinstance(candidatos, list):
        return [ImportRecord(chave, {"path": chave}, errors=("sem candidatos",))]
    observado = _observado_em(dados, path)
    registros: list[ImportRecord] = []
    for indice, candidato in enumerate(candidatos):
        if not isinstance(candidato, dict):
            continue
        id_fnet = _texto(candidato.get("id"))
        if not id_fnet:
            continue
        payload = {
            "ticker": "",
            "id_fnet": id_fnet,
            "primary_id": candidato.get("idMain"),
            "name": candidato.get("fundName") or "",
            "trading_name": candidato.get("tradingName"),
            "cnpj": _cnpj_do_trading_name(candidato.get("tradingName")),
            "fonte": "fund_classes",
            "observado_em": observado,
        }
        registros.append(ImportRecord(f"{chave}#{indice}", payload))
    return registros

def registros_codecvm(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Retorna ``codecvm_<TICKER>.json`` em aliases de empresa listada."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    if not dados.get("encontrado"):
        return []
    if not any(
        _texto(dados.get(campo))
        for campo in ("codeCVM", "nome", "cnpj", "isin", "typeBDR")
    ):
        return []
    ticker = path.stem.split("_")[-1].upper()
    payload = {
        "ticker": ticker,
        "code_cvm": dados.get("codeCVM"),
        "name": dados.get("nome"),
        "cnpj": dados.get("cnpj"),
        "isin": dados.get("isin"),
        "tipo_bdr": dados.get("typeBDR"),
        "segmento": dados.get("segmento"),
        "fonte": "codecvm",
        "observado_em": _observado_em(dados, path),
    }
    return [ImportRecord(chave, payload)]

def registro_carteira(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta um snapshot legado de carteira."""
    from flowscope.domain.market import CarteiraItem

    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    indice = _texto(dados.get("index")) or _indice_do_nome(path)
    tickers = dados.get("tickers")
    if not isinstance(tickers, list) or not tickers:
        return [
            ImportRecord(chave, {"path": chave}, errors=("sem tickers",))
        ]
    itens = [CarteiraItem(ticker=str(item).strip().upper()) for item in tickers if str(item).strip()]
    payload = {
        "indice": indice.upper(),
        "itens": itens,
        "observado_em": _observado_em(dados, path),
        "fonte": "portfolio",
    }
    return [ImportRecord(chave, payload)]

def registro_listagem(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta um snapshot legado de listagem de fundos."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    resultados = dados.get("results")
    if not isinstance(resultados, list):
        return [ImportRecord(chave, {"path": chave}, errors=("sem results",))]
    itens = _itens_listagem_legado(resultados)
    total = int(dados.get("total_records") or len(itens))
    completa = len(itens) == total
    payload = {
        "tipo_fundo": _tipo_listagem(path),
        "itens": itens,
        "completa": completa,
        "total_records": total,
        "observado_em": _observado_em(dados, path),
        "fonte": "fundos_listados",
    }
    return [ImportRecord(chave, payload)]
