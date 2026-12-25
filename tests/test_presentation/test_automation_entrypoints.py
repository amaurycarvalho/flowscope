from __future__ import annotations

import argparse
import json
from types import SimpleNamespace

from flowscope.presentation import cli_acoes, cli_consultas, composicao


class _Orquestrador:
    def __init__(self, *, bloqueado=False):
        self.chamadas = 0
        self.bloqueado = bloqueado

    def executar(self):
        self.chamadas += 1
        return SimpleNamespace(
            bloqueado=self.bloqueado,
            erro="operacao_em_andamento" if self.bloqueado else None,
            as_dict=lambda: {"sucesso": not self.bloqueado, "resultados": []},
        )


class _Housekeeping:
    def __init__(self):
        self.chamadas = 0

    def executar(self, **kwargs):
        self.chamadas += 1
        assert kwargs["automatico"] is True
        return {"sucesso": True, "removidos": 0}


def test_helper_executa_automacao_e_housekeeping():
    orq = _Orquestrador()
    hk = _Housekeeping()
    nucleo = SimpleNamespace(
        migration_orchestrator=orq, housekeeping_service=hk
    )
    relatorio = composicao.executar_migracao_automatica(nucleo)
    assert relatorio["sucesso"] is True
    assert relatorio["housekeeping"] == {"sucesso": True, "removidos": 0}
    assert orq.chamadas == 1
    assert hk.chamadas == 1


def test_helper_bloqueado_nao_dispara_housekeeping():
    orq = _Orquestrador(bloqueado=True)
    hk = _Housekeeping()
    relatorio = composicao.executar_migracao_automatica(
        SimpleNamespace(migration_orchestrator=orq, housekeeping_service=hk)
    )
    assert relatorio["sucesso"] is False
    assert hk.chamadas == 0


def test_comando_de_atualizacao_dispara_automacao(monkeypatch):
    orq = _Orquestrador()
    chamadas = []

    class _Service:
        def ensure_year(self, ano, force=False):
            chamadas.append((ano, force))
            return "ok"

        def listar_ano(self, ano):
            return {"ano": ano, "estado": "ok"}

    nucleo = SimpleNamespace(
        calendar=SimpleNamespace(service=_Service()),
        migration_orchestrator=orq,
    )
    monkeypatch.setattr(
        "flowscope.presentation.composicao.montar_nucleo", lambda: nucleo
    )
    resultado = cli_acoes.atualizar_feriados([2026])
    assert orq.chamadas == 1
    assert chamadas == [(2026, True)]
    assert resultado["falha"] is False


def test_leitura_exportacao_nao_dispara_automacao(monkeypatch, capsys):
    class _Store:
        def ler(self):
            return {"results": {"IFIX": {"tickers": []}}}

    orq = _Orquestrador()
    nucleo = SimpleNamespace(
        performance_snapshot_store=_Store(),
        migration_orchestrator=orq,
    )
    monkeypatch.setattr(
        "flowscope.presentation.composicao.montar_nucleo", lambda: nucleo
    )
    cli_consultas.executar_exportar(
        argparse.Namespace(
            comando="exportar",
            recurso="performance",
            formato="json",
            benchmark=None,
            saida=None,
        )
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["results"] == {"IFIX": {"tickers": []}}
    assert orq.chamadas == 0
