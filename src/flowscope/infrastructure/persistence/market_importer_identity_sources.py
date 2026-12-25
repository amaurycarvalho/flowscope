"""Parsers legados de identidade e resolução de fundos."""

from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.b3.fund_identity_store import SCHEMA_VERSION_IDENTIDADE
from flowscope.infrastructure.persistence.import_framework import ImportRecord
from flowscope.infrastructure.persistence.market_importer_common import (
    _cnpj_do_trading_name,
    _ler_json,
    _observado_em,
    _relativo,
    _texto,
)
from flowscope.infrastructure.persistence.paths import DataPaths


def registro_identidade(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta um arquivo de identidade de fundo."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    if dados.get("schema_version") != SCHEMA_VERSION_IDENTIDADE:
        return [
            ImportRecord(
                chave,
                {"path": chave},
                errors=("schema_version desconhecida",),
            )
        ]
    ticker = _texto(dados.get("ticker")) or path.stem.upper()
    id_fnet = _texto(dados.get("id_fnet"))
    if not ticker or not id_fnet:
        return [
            ImportRecord(
                chave,
                {"path": chave},
                errors=("identidade sem ticker/id_fnet",),
            )
        ]
    payload = {
        "ticker": ticker,
        "id_fnet": id_fnet,
        "primary_id": dados.get("primary_id"),
        "name": dados.get("name") or "",
        "trading_name": dados.get("trading_name"),
        "cnpj": dados.get("cnpj"),
        "type_fund": dados.get("type_fund"),
        "observado_em": _observado_em(dados, path),
    }
    return [ImportRecord(chave, payload)]

def registros_resolucao(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Retorna ``fund_resolution_<TICKER>.json`` em identidade."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    ticker = path.stem.split("_")[-1].upper()
    candidato = dados.get("candidato")
    if not isinstance(candidato, dict):
        return [ImportRecord(chave, {"path": chave}, errors=("sem candidato",))]
    id_fnet = _texto(candidato.get("id")) or _texto(dados.get("idFNET"))
    if not id_fnet:
        return [ImportRecord(chave, {"path": chave}, errors=("sem idFNET",))]
    payload = {
        "ticker": ticker,
        "id_fnet": id_fnet,
        "primary_id": candidato.get("idMain"),
        "name": candidato.get("fundName") or "",
        "trading_name": candidato.get("tradingName"),
        "cnpj": _cnpj_do_trading_name(candidato.get("tradingName")),
        "type_fund": dados.get("tipo_fund"),
        "fonte": "fund_resolution",
        "observado_em": _observado_em(dados, path),
    }
    return [ImportRecord(chave, payload)]
