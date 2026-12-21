"""Testes do store e aplicação de avaliações qualitativas."""

import json
from datetime import date
from decimal import Decimal

from flowscope.application.fundamental.qualitative import aplicar_qualitativas
from flowscope.domain.fundamental import DadosAvaliacao
from flowscope.infrastructure.fundamental.qualitative_store import (
    DIRETORIO_QUALITATIVAS,
    JsonQualitativeEvaluationStore,
)

REF = date(2026, 12, 19)


def test_store_e_aplicacao_de_rubrica_qualitativa(tmp_path):
    diretorio = tmp_path / DIRETORIO_QUALITATIVAS
    diretorio.mkdir(parents=True)
    (diretorio / "TEST3.json").write_text(
        json.dumps(
            {
                "avaliacoes": {
                    "moat": {
                        "criterio": "moat",
                        "conclusao": "Marca forte com vantagem de custo.",
                        "evidencias": [
                            {
                                "id_fonte": "DOC-1",
                                "fonte": "RI",
                                "trecho": "página 10",
                                "data": "2026-12-01",
                            }
                        ],
                        "fontes": ["RI"],
                        "data_referencia": "2026-12-01",
                        "confianca": "0.8",
                        "modelo": "teste",
                        "prompt_version": "v1",
                        "valor_rubrica": "82",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    store = JsonQualitativeEvaluationStore(tmp_path)
    dados = DadosAvaliacao(
        ticker="TEST3", tipo="ACAO", data_referencia=REF, preco=Decimal("10")
    )
    resultado = aplicar_qualitativas(dados, store)
    assert resultado.moat == Decimal("82")


def test_store_ignora_avaliacao_vencida(tmp_path):
    diretorio = tmp_path / DIRETORIO_QUALITATIVAS
    diretorio.mkdir(parents=True)
    (diretorio / "TEST3.json").write_text(
        json.dumps(
            {
                "avaliacoes": {
                    "moat": {
                        "criterio": "moat",
                        "conclusao": "Marca forte.",
                        "evidencias": [{"id_fonte": "DOC-1", "fonte": "RI"}],
                        "fontes": ["RI"],
                        "data_referencia": "2024-01-01",
                        "confianca": "0.8",
                        "modelo": "teste",
                        "prompt_version": "v1",
                        "valor_rubrica": "90",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    store = JsonQualitativeEvaluationStore(tmp_path)
    dados = DadosAvaliacao(
        ticker="TEST3", tipo="ACAO", data_referencia=REF, preco=Decimal("10")
    )
    resultado = aplicar_qualitativas(dados, store)
    assert resultado.moat is None
