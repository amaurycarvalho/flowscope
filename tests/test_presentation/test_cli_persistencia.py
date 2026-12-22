from __future__ import annotations

import json

import pytest

from flowscope.application.migrar_mercado import RelatorioMigracaoMercado
from flowscope.presentation import cli_persistencia
from flowscope.presentation.cli import build_parser


class TestParserPersistencia:
    def test_registra_migrar_mercado(self):
        args = build_parser().parse_args(["persistencia", "migrar-mercado", "--pretty"])
        assert args.comando == "persistencia"
        assert args.operacao == "migrar-mercado"
        assert args.pretty is True

    def test_argumento_invalido_rejeitado_sem_executar(self, monkeypatch):
        chamado = []
        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda: chamado.append(1),
        )
        with pytest.raises(SystemExit):
            build_parser().parse_args(
                ["persistencia", "migrar-mercado", "--nao-existe"]
            )
        assert chamado == []


class TestExecucaoPersistencia:
    def _args(self, **kwargs):
        import argparse

        base = {"comando": "persistencia", "operacao": "migrar-mercado", "pretty": False}
        base.update(kwargs)
        return argparse.Namespace(**base)

    def test_sucesso_imprime_relatorio_json(self, monkeypatch, capsys):
        class Servico:
            def executar(self, *, rollback=False):
                del rollback
                return RelatorioMigracaoMercado(
                    sucesso=True,
                    estado="sqlite",
                    ativo=True,
                    backup_path="/tmp/backup.db",
                    mensagem="Migração e cutover concluídos.",
                )

        class Caso:
            def __init__(self, _servico):
                pass

            def executar(self, *, rollback=False):
                return Servico().executar(rollback=rollback)

        monkeypatch.setattr(cli_persistencia, "_montar_servico", lambda: Servico())
        monkeypatch.setattr(cli_persistencia, "MigrarMercadoUseCase", Caso)
        cli_persistencia.executar_persistencia(self._args())
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert payload["estado"] == "sqlite"
        assert payload["backup_path"] == "/tmp/backup.db"

    def test_validacao_reprovada_retorna_erro_sem_ativar(self, monkeypatch, capsys):
        from flowscope.application.migrar_mercado import ResultadoValidacao

        class Servico:
            def executar(self, *, rollback=False):
                del rollback
                return RelatorioMigracaoMercado(
                    sucesso=False,
                    estado="legacy",
                    ativo=False,
                    validacao=ResultadoValidacao(
                        passed=False,
                        checks=({"name": "x", "passed": False, "details": "d"},),
                    ),
                    erro="validação de equivalência reprovada",
                    mensagem="Cutover bloqueado; fonte legada preservada.",
                )

        class Caso:
            def __init__(self, _servico):
                pass

            def executar(self, *, rollback=False):
                return Servico().executar(rollback=rollback)

        monkeypatch.setattr(cli_persistencia, "_montar_servico", lambda: Servico())
        monkeypatch.setattr(cli_persistencia, "MigrarMercadoUseCase", Caso)
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(self._args())
        assert exc.value.code == 1
        saida = capsys.readouterr()
        payload = json.loads(saida.out)
        assert payload["sucesso"] is False
        assert payload["estado"] == "legacy"
        assert "Erro (migracao_mercado)" in saida.err

    def test_falha_de_servico_vira_relatorio_json(self, monkeypatch, capsys):
        def falha():
            raise RuntimeError("banco indisponível")

        monkeypatch.setattr(cli_persistencia, "_montar_servico", falha)
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(self._args())
        assert exc.value.code == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is False
        assert "banco indisponível" in payload["erro"]

    def test_operacao_desconhecida_retorna_erro(self, capsys):
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(self._args(operacao="outra"))
        assert exc.value.code == 1
        assert json.loads(capsys.readouterr().out)["erro"] == "operacao_ausente"
