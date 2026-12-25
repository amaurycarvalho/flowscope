"""Leitores legados de guidance e inferências de direitos/obrigações."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from flowscope.application.renda_fixa.serializacao_inferencias import (
    carteira_inferencias_de_dict,
    inferencia_de_dict,
)
from flowscope.domain.fii.guidance import (
    METODO_DETERMINISTICO,
    AvaliacaoGuidance,
    Guidance,
)
from flowscope.domain.renda_fixa import CarteiraInferencias
from flowscope.infrastructure.persistence.documents_codecs import (
    CHAVE_LEGADA,
    avaliacao_de_dict,
    avaliacao_de_registro_legado,
)
from flowscope.infrastructure.persistence.documents_import_files import (
    _arquivo_invalido,
    _ler_json,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord


def _avaliacoes_do_arquivo_guidance(
    dados: dict,
) -> dict[str, AvaliacaoGuidance]:
    """Interpreta arquivo de guidance v1 ou v2, devolvendo entradas válidas."""
    if dados.get("schema_version") == 2:
        bruto = dados.get("avaliacoes")
        if not isinstance(bruto, dict):
            return {}
        return {
            chave: avaliacao
            for chave, valor in bruto.items()
            if isinstance(chave, str)
            and (avaliacao := avaliacao_de_registro_legado(valor)) is not None
        }
    guidance = _guidance_v1(dados.get("guidance"))
    if guidance is None:
        return {}
    return {
        CHAVE_LEGADA: AvaliacaoGuidance(
            metodo=METODO_DETERMINISTICO,
            data_relatorio=guidance.data_relatorio,
            caminho_pdf=guidance.caminho_pdf,
            guidance=guidance,
        )
    }


def _guidance_v1(bruto: object) -> Guidance | None:
    """Reconstrói o guidance único do formato v1."""
    if not isinstance(bruto, dict):
        return None
    try:
        valor_min = bruto.get("valor_min")
        valor_max = bruto.get("valor_max")
        from decimal import Decimal

        data_relatorio = date.fromisoformat(str(bruto.get("data_relatorio")))
        valor_min_d = Decimal(str(valor_min))
        valor_max_d = Decimal(str(valor_max))
    except Exception:
        return None
    periodo = bruto.get("periodo")
    caminho = bruto.get("caminho_pdf")
    return Guidance(
        valor_min=valor_min_d,
        valor_max=valor_max_d,
        periodo=periodo if isinstance(periodo, str) else "",
        data_relatorio=data_relatorio,
        caminho_pdf=caminho if isinstance(caminho, str) else None,
    )


def _carregar_guidance(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega o ledger de guidance de um ticker, reportando entradas inválidas."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "ledger de guidance não é objeto")]
    ticker = path.stem.upper()
    avaliacoes = _avaliacoes_do_arquivo_guidance(dados)
    registros = [
        _registro_guidance(ticker, chave, avaliacao)
        for chave, avaliacao in avaliacoes.items()
    ]
    registros.extend(_registros_guidance_invalidos(ticker, dados, avaliacoes))
    return registros


def _registro_guidance(
    ticker: str, chave: str, avaliacao: AvaliacaoGuidance
) -> ImportRecord:
    """Monta o registro válido de uma avaliação de guidance."""
    return ImportRecord(
        natural_key=f"{ticker}|{chave}",
        payload={
            "tipo_registro": "guidance",
            "ticker": ticker,
            "chave": chave,
            "avaliacao": avaliacao_de_dict(avaliacao),
        },
    )


def _registros_guidance_invalidos(
    ticker: str,
    dados: dict,
    avaliacoes: dict[str, AvaliacaoGuidance],
) -> list[ImportRecord]:
    """Reporta entradas de guidance inválidas sem interromper a importação."""
    if dados.get("schema_version") == 2:
        return _registros_guidance_v2_invalidos(ticker, dados.get("avaliacoes"))
    if dados.get("guidance") is not None and not avaliacoes:
        return [
            ImportRecord(
                natural_key=ticker,
                payload={},
                errors=("guidance v1 inválido",),
            )
        ]
    return []


def _registros_guidance_v2_invalidos(
    ticker: str, bruto: object
) -> list[ImportRecord]:
    """Reporta entradas inválidas do formato v2 do ledger."""
    if bruto is None:
        return []
    if not isinstance(bruto, dict):
        return [
            ImportRecord(
                natural_key=ticker,
                payload={},
                errors=("avaliações de guidance inválidas",),
            )
        ]
    registros: list[ImportRecord] = []
    for chave, valor in bruto.items():
        if not isinstance(chave, str) or avaliacao_de_registro_legado(valor) is None:
            registros.append(
                ImportRecord(
                    natural_key=f"{ticker}|{chave}",
                    payload={},
                    errors=("entrada de guidance inválida",),
                )
            )
    return registros


def _carregar_inferencias(cache_root: Path, path: Path) -> list[ImportRecord]:
    """Carrega as inferências de direitos/obrigações de um ticker."""
    dados, erro = _ler_json(path)
    if erro is not None:
        return [_arquivo_invalido(path, erro)]
    if not isinstance(dados, dict):
        return [_arquivo_invalido(path, "cache de inferências não é objeto")]
    ticker = path.stem.upper()
    try:
        carteira = carteira_inferencias_de_dict(dados)
    except (TypeError, ValueError) as exc:
        return [_arquivo_invalido(path, f"inferências inválidas: {exc}")]
    if not carteira.ticker:
        carteira = CarteiraInferencias(
            ticker=ticker,
            parser_version=carteira.parser_version,
            adquirido_em=carteira.adquirido_em,
            itens=carteira.itens,
        )
    registros = [
        ImportRecord(
            natural_key=ticker,
            payload={
                "tipo_registro": "inferencias",
                "ticker": ticker,
                "carteira": _carteira_para_payload(carteira),
            },
        )
    ]
    for indice, bruto in enumerate(dados.get("itens") or []):
        if inferencia_de_dict(bruto) is None:
            registros.append(
                ImportRecord(
                    natural_key=f"{ticker}|item:{indice}",
                    payload={},
                    errors=("item de inferência inválido",),
                )
            )
    return registros


def _carteira_para_payload(carteira: CarteiraInferencias) -> dict:
    """Serializa a carteira para o payload do record de importação."""
    return {
        "ticker": carteira.ticker,
        "parser_version": carteira.parser_version,
        "adquirido_em": carteira.adquirido_em,
        "itens": [
            {
                "tipo": item.tipo.value,
                "papel": item.papel.value,
                "descricao": item.descricao,
                "documento": item.documento,
                "chave_documento": item.chave_documento,
                "hash_resumo": item.hash_resumo,
                "trecho": item.trecho,
                "confianca": item.confianca,
                "data_referencia": (
                    item.data_referencia.isoformat()
                    if item.data_referencia is not None
                    else None
                ),
                "fonte": item.fonte,
                "identificacao": item.identificacao,
            }
            for item in carteira.itens
        ],
    }


