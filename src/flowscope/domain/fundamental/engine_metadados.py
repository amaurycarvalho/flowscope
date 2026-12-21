"""Hashes e identificador determinístico das execuções."""

import hashlib
from dataclasses import asdict

from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.normalization import hash_entradas

_CAMPOS_QUALITATIVOS = frozenset(
    {
        "moat",
        "gestao",
        "compreensibilidade",
        "previsibilidade",
        "governanca",
        "governanca_fii",
        "gestao_fii",
        "governanca_bdr",
        "qualidade_ativos_subjacentes",
        "qualidade_imoveis",
        "participacoes_qualidade",
    }
)


def _entradas_hash(dados: DadosAvaliacao) -> tuple[dict[str, object], str, str, str]:
    """Monta entradas normalizadas e hashes financeiro/qualitativo/total."""
    entradas = asdict(dados)
    total = hash_entradas(entradas)
    qualitativas = {
        chave: entradas[chave]
        for chave in _CAMPOS_QUALITATIVOS
        if chave in entradas
    }
    financeiras = {
        chave: valor
        for chave, valor in entradas.items()
        if chave not in _CAMPOS_QUALITATIVOS
        and chave not in ("preco", "data_referencia")
    }
    return (
        entradas,
        total,
        hash_entradas(financeiras),
        hash_entradas(qualitativas),
    )

def _execution_id(
    dados: DadosAvaliacao,
    hash_total: str,
    criterios_versao: str,
    parametros_versao: str,
    valuation_version: str,
    engine_version: str,
) -> str:
    """Gera identificador determinístico da execução."""
    base = "|".join(
        (
            dados.ticker,
            dados.data_referencia.isoformat() if dados.data_referencia else "",
            str(dados.preco),
            hash_total,
            criterios_versao,
            parametros_versao,
            valuation_version,
            engine_version,
        )
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:32]
