"""Helpers compartilhados da validação de equivalência de mercado."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from flowscope.infrastructure.persistence.decimals import canonical_text

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.market_repositories import (
        MarketRepository,
    )


def _ler_json(path: Path) -> dict[str, object] | None:
    """Lê JSON legado, devolvendo ``None`` quando inválido."""
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return dados if isinstance(dados, dict) else None


def _hash_provento(provento: object) -> str:
    """Recalcula o hash canônico dos campos normalizados do provento."""
    payload = {
        "instrumento_id": getattr(provento, "instrumento_id", None),
        "tipo": getattr(provento, "tipo", ""),
        "data_base": _iso_ou_none(getattr(provento, "data_base", None)),
        "data_pagamento": _iso_ou_none(
            getattr(provento, "data_pagamento", None)
        ),
        "data_informacao": _iso_ou_none(
            getattr(provento, "data_informacao", None)
        ),
        "valor": canonical_text(getattr(provento, "valor_por_unidade", "0")),
    }
    texto = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _iso_ou_none(valor: object) -> str | None:
    """Normaliza data opcional para ISO."""
    return valor.isoformat() if isinstance(valor, date) else None










def _identidade_equivalente(dados: dict[str, object], persistido: object) -> bool:
    """Compara o arquivo de identidade com a identidade persistida."""
    if persistido is None:
        return False
    return (
        str(dados.get("id_fnet") or "") == getattr(persistido, "id_fnet", "")
        and _texto(dados.get("primary_id"))
        == getattr(persistido, "primary_id", None)
        and str(dados.get("name") or "") == getattr(persistido, "name", "")
        and _texto(dados.get("trading_name"))
        == getattr(persistido, "trading_name", None)
        and _texto(dados.get("cnpj")) == getattr(persistido, "cnpj", None)
        and _texto(dados.get("type_fund"))
        == getattr(persistido, "type_fund", None)
    )


def _texto(valor: object) -> str | None:
    """Retorna valor opcional em texto não vazio."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None










def _comparar_proventos_esperados(
    repo: MarketRepository,
    esperados: Mapping[str, Sequence[Mapping[str, object]]],
) -> list[str]:
    """Verifica proventos representativos contra o banco."""
    falhas: list[str] = []
    for ticker, lista in esperados.items():
        atuais = repo.obter_proventos(ticker)
        for item in lista:
            if not _provento_encontrado(item, atuais):
                falhas.append(
                    f"{ticker}: provento {item.get('tipo')} "
                    f"{item.get('data_base')} ausente/divergente"
                )
    return falhas


def _provento_encontrado(item: Mapping[str, object], atuais: Sequence[object]) -> bool:
    """Indica se o provento esperado existe com mesmo tipo/data/valor."""
    for atual in atuais:
        if (
            str(item.get("tipo") or "") == getattr(atual, "tipo", None)
            and _data_iso(item.get("data_base"))
            == getattr(atual, "data_base", None)
            and str(item.get("valor") or "")
            == str(getattr(atual, "valor_por_unidade", ""))
        ):
            return True
    return False


def _data_iso(valor: object) -> date | None:
    """Retorna valor de data para ``date``."""
    if isinstance(valor, date):
        return valor
    if valor is None:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


