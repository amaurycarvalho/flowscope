"""Parsers legados de séries de índice, short interest e CSVs diários."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from flowscope.infrastructure.b3.index_history_cache import (
    closes_from_values as _closes_from_values,
)
from flowscope.infrastructure.b3.parser import ParseError, parse_csv
from flowscope.infrastructure.persistence.import_framework import ImportRecord
from flowscope.infrastructure.persistence.market_importer_common import (
    _DATA_NO_NOME,
    _EMPRESTIMO_NO_NOME,
    _HISTORICO_NO_NOME,
    _agora_do_arquivo,
    _hash_arquivo,
    _ler_json,
    _observado_em,
    _relativo,
    _saldos_legados,
    _texto,
)
from flowscope.infrastructure.persistence.paths import DataPaths


def registro_historico(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta uma série anual persistida em cache."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    casamento = _HISTORICO_NO_NOME.match(path.name)
    indice = _texto(dados.get("index")) or (
        casamento.group(1) if casamento else ""
    )
    values = dados.get("values")
    if not indice or not isinstance(values, list):
        return [
            ImportRecord(chave, {"path": chave}, errors=("série inválida",))
        ]
    closes = _closes_from_values(values)
    payload = {
        "indice": indice.upper(),
        "closes": closes,
        "observado_em": _observado_em(dados, path),
    }
    return [ImportRecord(chave, payload)]

def registro_short_interest(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta um mapa diário legado de ações alugadas."""
    chave = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [ImportRecord(chave, {"path": chave}, errors=(erro or "",))]
    casamento = _EMPRESTIMO_NO_NOME.match(path.name)
    if casamento is None:
        return [
            ImportRecord(chave, {"path": chave}, errors=("data ausente",))
        ]
    mapa_bruto = dados.get("data")
    if not isinstance(mapa_bruto, dict):
        return [ImportRecord(chave, {"path": chave}, errors=("sem data",))]
    saldos = _saldos_legados(mapa_bruto)
    payload = {
        "data_referencia": date.fromisoformat(casamento.group(1)),
        "saldos": saldos,
        "observado_em": _observado_em(dados, path),
    }
    return [ImportRecord(chave, payload)]

def registro_csv(paths: DataPaths, path: Path) -> list[ImportRecord]:
    """Interpreta um CSV consolidado, registrando hash e caminho relativo."""
    chave = _relativo(paths, path)
    casamento = _DATA_NO_NOME.match(path.name)
    if casamento is None:
        return [ImportRecord(chave, {"path": chave}, errors=("data ausente",))]
    try:
        conteudo = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [
            ImportRecord(chave, {"path": chave}, errors=(str(exc),))
        ]
    qual = _observado_em({"cached_at": _agora_do_arquivo(path)}, path)
    try:
        trades = parse_csv(conteudo)
    except ParseError as exc:
        return [
            ImportRecord(chave, {"path": chave}, errors=(str(exc),))
        ]
    payload = {
        "data_pregao": date.fromisoformat(casamento.group(1)),
        "caminho_relativo": chave,
        "hash_sha256": _hash_arquivo(path),
        "trades": trades,
        "observado_em": qual,
    }
    return [ImportRecord(chave, payload, content_hash=payload["hash_sha256"])]
