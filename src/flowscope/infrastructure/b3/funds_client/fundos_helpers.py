"""Heurísticas de identificação e conversão de fundos da B3."""

from __future__ import annotations

from flowscope.domain.cvm import normalizar_cnpj
from flowscope.infrastructure.b3.funds_client.fundos_types import (
    ListagemFundos,
)


def _fund_root(ticker: str) -> str:
    """Remove o sufixo numérico do ticker, devolvendo o código do fundo."""
    ticker = ticker.strip().upper()
    raiz = ticker.rstrip("0123456789")
    return raiz or ticker


def _selecionar_fund(candidatos: list[dict]) -> dict | None:
    """Seleciona o registro cujo ``id`` é usado nas consultas de relatórios.

    Prefere o registro com ``idMain`` não nulo (RFC-008 §3); sem ele, recorre à
    heurística legada de ignorar o registro cujo ``tradingName`` começa com
    ``Fundo:``.
    """
    derivados = [item for item in candidatos if item.get("idMain") is not None]
    if derivados:
        return derivados[0]
    for item in candidatos:
        if "Fundo:" in str(item.get("tradingName", "")):
            continue
        if item.get("id"):
            return item
    return candidatos[0] if candidatos else None


def _listagem_de_snapshot(snapshot: object) -> ListagemFundos:
    """Retorna ``ListagemFundos`` a partir do snapshot persistido."""
    fundos: list[dict] = []
    for item in getattr(snapshot, "itens", ()):
        registro: dict[str, object] = {"acronym": item.acronym}
        if item.id_primario is not None:
            registro["id"] = item.id_primario
        if item.fund_name is not None:
            registro["fundName"] = item.fund_name
        if item.trading_name is not None:
            registro["tradingName"] = item.trading_name
        fundos.append(registro)
    return ListagemFundos(
        fundos,
        bool(getattr(snapshot, "completa", True)),
        int(getattr(snapshot, "total_records", len(fundos))),
    )


def _candidato_de_identidade(identidade: object) -> dict[str, object]:
    """Retorna o dicionário de candidato a partir da identidade persistida."""
    candidato: dict[str, object] = {
        "id": identidade.id_fnet,
        "fundName": identidade.name,
    }
    if identidade.primary_id is not None:
        candidato["idMain"] = identidade.primary_id
    if identidade.trading_name is not None:
        candidato["tradingName"] = identidade.trading_name
    elif identidade.cnpj is not None:
        candidato["tradingName"] = identidade.cnpj
    return candidato


def _cnpj_valido(valor: object) -> str | None:
    """Retorna CNPJ normalizado de 14 dígitos, ou ``None``."""
    if not valor:
        return None
    cnpj = normalizar_cnpj(str(valor))
    return cnpj if len(cnpj) == 14 else None
