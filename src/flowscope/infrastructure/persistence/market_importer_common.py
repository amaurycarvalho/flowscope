"""Helpers compartilhados dos importadores legados de mercado."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from flowscope.domain.market import ListagemFundosItem
from flowscope.infrastructure.persistence.paths import DataPaths

#: Domínio de importação/cutover de mercado.
DOMINIO = "mercado"

_DATA_NO_NOME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.csv$")
_EMPRESTIMO_NO_NOME = re.compile(
    r"^b3_emprestimos_.+_(\d{4}-\d{2}-\d{2})\.json$"
)
_HISTORICO_NO_NOME = re.compile(r"^index_history_([A-Z0-9]+)_(\d{4})\.json$")
_LISTAGEM_NO_NOME = re.compile(
    r"^fundos_listados_(?:.+_)?([A-Z0-9-]+)\.json$"
)


def _agora_do_arquivo(path: Path) -> str:
    """Retorna o instante de modificação do arquivo em ISO UTC."""
    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat()


def _observado_em(dados: Mapping[str, object], path: Path) -> str:
    """Usa ``cached_at`` do legado ou o mtime do arquivo, sem inventar dado."""
    bruto = dados.get("cached_at") or dados.get("updated_at")
    if isinstance(bruto, str) and bruto.strip():
        return bruto
    return _agora_do_arquivo(path)


def _relativo(paths: DataPaths, path: Path) -> str:
    """Retorna o caminho do arquivo em referência relativa à raiz lógica."""
    return paths.legacy_relative_path(path)


def _ler_json(path: Path) -> tuple[dict[str, object] | None, str | None]:
    """Lê JSON de um arquivo legado, devolvendo erro textual quando inválido."""
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"arquivo ilegível/inválido: {exc}"
    if not isinstance(dados, dict):
        return None, "JSON legado não é um objeto"
    return dados, None


def _hash_arquivo(path: Path) -> str:
    """Calcula SHA-256 dos bytes originais do arquivo."""
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()



def _desfecho_contagem(contagem: Mapping[str, int]) -> str:
    """Traduz contadores do repositório em desfecho do framework."""
    if contagem.get("inserted"):
        return "inserted"
    if contagem.get("updated"):
        return "updated"
    return "ignored"


def _texto(valor: object) -> str | None:
    """Retorna valor opcional em texto não vazio."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None



def _itens_listagem_legado(
    resultados: Sequence[object],
) -> list[Any]:
    """Normaliza itens de listagem legados para o modelo do repositório."""
    from flowscope.domain.market import ListagemFundosItem

    itens: list[ListagemFundosItem] = []
    for item in resultados:
        if not isinstance(item, dict):
            continue
        acronym = _texto(item.get("acronym"))
        if not acronym:
            continue
        id_primario = item.get("id")
        itens.append(
            ListagemFundosItem(
                acronym=acronym.upper(),
                id_primario=(
                    str(id_primario) if id_primario is not None else None
                ),
                fund_name=(
                    _texto(item.get("fundName")) or _texto(item.get("name"))
                ),
                trading_name=_texto(item.get("tradingName")),
            )
        )
    return itens


def _tipo_listagem(path: Path) -> str:
    """Deriva o tipo de fundo do nome do arquivo legado."""
    casamento = _LISTAGEM_NO_NOME.match(path.name)
    return (casamento.group(1) if casamento else "").upper()


def _indice_do_nome(path: Path) -> str:
    """Deriva o índice do nome ``portfolio_<ÍNDICE>.json``."""
    return path.stem.removeprefix("portfolio_").upper()


def _cnpj_do_trading_name(valor: object) -> str | None:
    """Extrai CNPJ de 14 dígitos de um tradingName, quando presente."""
    if not valor:
        return None
    digitos = "".join(ch for ch in str(valor) if ch.isdigit())
    return digitos if len(digitos) == 14 else None


def _saldos_legados(mapa_bruto: Mapping[str, object]) -> dict[str, Decimal]:
    """Retorna o mapa legado ticker→saldo em ``Decimal`` exatos."""
    saldos: dict[str, Decimal] = {}
    for ticker, valor in mapa_bruto.items():
        normalizado = str(ticker).strip().upper()
        if not normalizado:
            continue
        try:
            saldos[normalizado] = Decimal(str(valor))
        except InvalidOperation:
            continue
    return saldos


