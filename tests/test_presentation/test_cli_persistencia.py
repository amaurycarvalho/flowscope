from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from types import SimpleNamespace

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


class TestNovosSubcomandosPersistencia:
    @pytest.mark.parametrize(
        "operacao",
        ["migrar-fundamentos", "migrar-direitos-obrigacoes"],
    )
    def test_parser_registra_subcomandos_de_fundamentos_e_direitos(
        self, operacao
    ):
        args = build_parser().parse_args(
            ["persistencia", operacao, "--pretty"]
        )
        assert args.comando == "persistencia"
        assert args.operacao == operacao
        assert args.pretty is True

    @pytest.mark.parametrize(
        "operacao",
        ["migrar-fundamentos", "migrar-direitos-obrigacoes"],
    )
    def test_argumento_invalido_rejeitado_sem_executar(self, monkeypatch, operacao):
        chamado = []
        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: chamado.append(1),
        )
        with pytest.raises(SystemExit):
            build_parser().parse_args(
                ["persistencia", operacao, "--nao-existe"]
            )
        assert chamado == []

    @pytest.mark.parametrize(
        ("operacao", "classe_resultado", "dominio"),
        [
            (
                "migrar-fundamentos",
                "MigrarFundamentosUseCase",
                "fundamentos",
            ),
            (
                "migrar-direitos-obrigacoes",
                "MigrarDireitosObrigacoesUseCase",
                "direitos_obrigacoes",
            ),
        ],
    )
    def test_sucesso_imprime_relatorio_json(
        self, monkeypatch, capsys, operacao, classe_resultado, dominio
    ):
        from flowscope.application.migrar_dominio import (
            RelatorioMigracaoDominio,
        )

        class Servico:
            pass

        class Caso:
            def __init__(self, _servico):
                pass

            def executar(self, *, rollback=False):
                del rollback
                return RelatorioMigracaoDominio(
                    dominio=dominio,
                    sucesso=True,
                    estado="sqlite",
                    ativo=True,
                    backup_path="/tmp/backup.db",
                    mensagem="Migração e cutover concluídos.",
                )

        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: Servico(),
        )
        monkeypatch.setattr(cli_persistencia, classe_resultado, Caso)
        cli_persistencia.executar_persistencia(
            argparse.Namespace(
                comando="persistencia", operacao=operacao, pretty=False
            )
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert payload["dominio"] == dominio
        assert payload["estado"] == "sqlite"
        assert payload["backup_path"] == "/tmp/backup.db"

    @pytest.mark.parametrize(
        ("operacao", "classe_resultado", "dominio"),
        [
            (
                "migrar-fundamentos",
                "MigrarFundamentosUseCase",
                "fundamentos",
            ),
            (
                "migrar-direitos-obrigacoes",
                "MigrarDireitosObrigacoesUseCase",
                "direitos_obrigacoes",
            ),
        ],
    )
    def test_validacao_reprovada_retorna_erro_sem_ativar(
        self, monkeypatch, capsys, operacao, classe_resultado, dominio
    ):
        from flowscope.application.migrar_dominio import (
            RelatorioMigracaoDominio,
            ResultadoValidacao,
        )

        class Servico:
            pass

        class Caso:
            def __init__(self, _servico):
                pass

            def executar(self, *, rollback=False):
                del rollback
                return RelatorioMigracaoDominio(
                    dominio=dominio,
                    sucesso=False,
                    estado="legacy",
                    ativo=False,
                    validacao=ResultadoValidacao(
                        passed=False,
                        checks=(
                            {
                                "name": "x",
                                "passed": False,
                                "details": "d",
                            },
                        ),
                    ),
                    erro="validação de equivalência reprovada",
                    mensagem="Cutover bloqueado; fonte legada preservada.",
                )

        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: Servico(),
        )
        monkeypatch.setattr(cli_persistencia, classe_resultado, Caso)
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(
                argparse.Namespace(
                    comando="persistencia", operacao=operacao, pretty=False
                )
            )
        assert exc.value.code == 1
        saida = capsys.readouterr()
        payload = json.loads(saida.out)
        assert payload["sucesso"] is False
        assert payload["estado"] == "legacy"
        assert "Erro (migracao_" in saida.err

    @pytest.mark.parametrize(
        "operacao",
        ["migrar-fundamentos", "migrar-direitos-obrigacoes"],
    )
    def test_falha_de_servico_vira_relatorio_json(
        self, monkeypatch, capsys, operacao
    ):
        def falha(*_args, **_kwargs):
            raise RuntimeError("banco indisponível")

        monkeypatch.setattr(cli_persistencia, "_montar_servico", falha)
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(
                argparse.Namespace(
                    comando="persistencia", operacao=operacao, pretty=False
                )
            )
        assert exc.value.code == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is False
        assert "banco indisponível" in payload["erro"]


class TestSubcomandosOperacionais:
    def test_parser_registra_comandos_e_opcoes(self):
        parser = build_parser()
        assert parser.parse_args(
            ["persistencia", "diagnostico", "--pretty"]
        ).operacao == "diagnostico"
        integ = parser.parse_args(
            ["persistencia", "integridade", "--arquivo", "b.db"]
        )
        assert integ.arquivo == "b.db"
        backup = parser.parse_args(
            ["persistencia", "backup", "--rotulo", "manual"]
        )
        assert backup.rotulo == "manual"
        restaurar = parser.parse_args(
            ["persistencia", "restaurar", "b.db", "--confirmar"]
        )
        assert restaurar.confirmar is True
        assert restaurar.arquivo == "b.db"
        assert parser.parse_args(
            ["persistencia", "manutencao", "otimizar", "--pretty"]
        ).manutencao_acao == "otimizar"
        assert parser.parse_args(
            ["persistencia", "manutencao", "checkpoint"]
        ).manutencao_acao == "checkpoint"
        vacuum = parser.parse_args(
            ["persistencia", "manutencao", "vacuum", "--confirmar"]
        )
        assert vacuum.confirmar is True
        retencao = parser.parse_args(
            ["persistencia", "retencao", "--dry-run", "--pretty"]
        )
        assert retencao.dry_run is True

    def test_diagnostico_pretty_imprime_json_indentado(
        self, monkeypatch, capsys
    ):
        calls = []

        class Ops:
            def diagnostico(self):
                calls.append("diagnostico")
                return {"sucesso": True, "runtime": {"schema_version": 18}}

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        args = build_parser().parse_args(
            ["persistencia", "diagnostico", "--pretty"]
        )
        cli_persistencia.executar_persistencia(args)
        saida = capsys.readouterr().out
        assert '\n  "sucesso": true' in saida
        assert json.loads(saida)["runtime"]["schema_version"] == 18
        assert calls == ["diagnostico"]

    def test_backup_e_integridade_e_retencao_imprimem_json(
        self, monkeypatch, capsys
    ):
        calls = []

        class Ops:
            def backup(self, rotulo=None):
                calls.append(("backup", rotulo))
                return {"sucesso": True, "backup": {"path": "/tmp/b.db"}}

            def integridade(self, arquivo=None):
                calls.append(("integridade", arquivo))
                return {
                    "sucesso": True,
                    "ok": True,
                    "messages": ["ok"],
                    "foreign_key_violations": [],
                }

            def retencao(self, dry_run=False):
                calls.append(("retencao", dry_run))
                return {"sucesso": True, "dry_run": dry_run, "alvos": []}

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        for argv, esperado in (
            (
                ["persistencia", "backup", "--rotulo", "x"],
                {"sucesso": True},
            ),
            (
                [
                    "persistencia",
                    "integridade",
                    "--arquivo",
                    "c.db",
                ],
                {"ok": True},
            ),
            (
                ["persistencia", "retencao", "--dry-run"],
                {"dry_run": True},
            ),
        ):
            cli_persistencia.executar_persistencia(
                build_parser().parse_args(argv)
            )
            payload = json.loads(capsys.readouterr().out)
            for chave, valor in esperado.items():
                assert payload[chave] == valor
        assert calls == [
            ("backup", "x"),
            ("integridade", "c.db"),
            ("retencao", True),
        ]

    def test_falha_de_integridade_retorna_codigo_nao_zero(
        self, monkeypatch, capsys
    ):
        class Ops:
            def integridade(self, _arquivo=None):
                return {
                    "sucesso": False,
                    "ok": False,
                    "messages": ["corrompido"],
                    "foreign_key_violations": [],
                }

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(
                build_parser().parse_args(["persistencia", "integridade"])
            )
        assert exc.value.code == 1
        saida = capsys.readouterr()
        assert json.loads(saida.out)["sucesso"] is False
        assert "corrompido" in saida.err

    @pytest.mark.parametrize(
        ("argv", "metodo"),
        [
            (["persistencia", "manutencao", "otimizar"], "manutencao_otimizar"),
            (
                ["persistencia", "manutencao", "checkpoint"],
                "manutencao_checkpoint",
            ),
            (
                ["persistencia", "manutencao", "vacuum", "--confirmar"],
                "manutencao_vacuum",
            ),
        ],
    )
    def test_manutencao_despacha_acao(
        self, monkeypatch, capsys, argv, metodo
    ):
        del metodo
        chamadas = []

        class Ops:
            def manutencao_otimizar(self):
                chamadas.append(("otimizar", None))
                return {"sucesso": True, "kind": "optimize"}

            def manutencao_checkpoint(self):
                chamadas.append(("checkpoint", None))
                return {"sucesso": True, "kind": "checkpoint"}

            def manutencao_vacuum(self, *, confirmado=False):
                chamadas.append(("vacuum", confirmado))
                return {"sucesso": True, "kind": "vacuum"}

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        cli_persistencia.executar_persistencia(build_parser().parse_args(argv))
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert chamadas

    def test_erro_de_servico_vira_json_e_stderr(self, monkeypatch, capsys):
        class Ops:
            def backup(self, _rotulo=None):
                raise RuntimeError("sem permissão")

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        with pytest.raises(SystemExit) as exc:
            cli_persistencia.executar_persistencia(
                build_parser().parse_args(["persistencia", "backup"])
            )
        assert exc.value.code == 1
        saida = capsys.readouterr()
        assert json.loads(saida.out)["sucesso"] is False
        assert "sem permissão" in saida.err

    def test_logger_nao_polui_stdout_json(self, monkeypatch, capsys):
        class Ops:
            def diagnostico(self):
                logging.getLogger("flowscope").warning("aviso interno")
                return {"sucesso": True}

        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=Ops()),
        )
        cli_persistencia.executar_persistencia(
            build_parser().parse_args(["persistencia", "diagnostico"])
        )
        saida = capsys.readouterr()
        assert json.loads(saida.out)["sucesso"] is True
        assert "aviso interno" not in saida.out


class TestConfirmacoesEControles:
    def _runtime(self, tmp_path):
        from flowscope.infrastructure.persistence.bootstrap import (
            initialize_persistence,
        )
        from flowscope.infrastructure.persistence.operations import (
            PersistenceOperations,
        )
        from flowscope.infrastructure.persistence.paths import DataPaths

        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        ops = PersistenceOperations(runtime.manager, paths, runtime.backup)
        return runtime, paths, ops

    def _executar_ops(self, monkeypatch, ops, argv):
        monkeypatch.setattr(
            "flowscope.presentation.composicao.montar_nucleo",
            lambda: SimpleNamespace(persistence_operations=ops),
        )
        cli_persistencia.executar_persistencia(build_parser().parse_args(argv))

    def test_restaurar_sem_confirmar_recusa_sem_restaurar(
        self, tmp_path, monkeypatch, capsys
    ):
        runtime, _paths, ops = self._runtime(tmp_path)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS dados_r "
                "(id INTEGER PRIMARY KEY, v TEXT)"
            )
            conn.execute("INSERT INTO dados_r (v) VALUES ('atual')")
        backup = runtime.backup.create_backup(label="antes")
        with runtime.manager.write_transaction() as conn:
            conn.execute("UPDATE dados_r SET v = 'mudou'")
        with pytest.raises(SystemExit) as exc:
            self._executar_ops(
                monkeypatch,
                ops,
                ["persistencia", "restaurar", str(backup.path)],
            )
        assert exc.value.code == 1
        assert "confirmação" in capsys.readouterr().err
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT v FROM dados_r").fetchone()[0] == "mudou"

    def test_restaurar_confirmado_restaura(
        self, tmp_path, monkeypatch, capsys
    ):
        runtime, _paths, ops = self._runtime(tmp_path)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS dados_rc "
                "(id INTEGER PRIMARY KEY, v TEXT)"
            )
            conn.execute("INSERT INTO dados_rc (v) VALUES ('original')")
        backup = runtime.backup.create_backup(label="antes")
        with runtime.manager.write_transaction() as conn:
            conn.execute("UPDATE dados_rc SET v = 'depois'")
        self._executar_ops(
            monkeypatch,
            ops,
            [
                "persistencia",
                "restaurar",
                str(backup.path),
                "--confirmar",
            ],
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert "candidato" in payload["comparacao"]
        assert "atual" in payload["comparacao"]
        with runtime.manager.connection() as conn:
            assert (
                conn.execute("SELECT v FROM dados_rc").fetchone()[0]
                == "original"
            )

    def test_restaurar_bloqueia_anterior_importacao_com_legado_removido(
        self, tmp_path, monkeypatch, capsys
    ):
        import os
        from datetime import UTC, datetime, timedelta

        runtime, _paths, ops = self._runtime(tmp_path)
        backup = runtime.backup.create_backup(label="antigo")
        antigo = (datetime.now(UTC) - timedelta(days=5)).timestamp()
        os.utime(backup.path, (antigo, antigo))
        recente = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO import_runs "
                "(domain, dataset, source, data_type, status, started_at, "
                "finished_at, app_version) "
                "VALUES ('mercado', 'd', 's', 'x', 'completed', ?, ?, '1')",
                (recente, recente),
            )
            cursor = conn.execute(
                "INSERT INTO housekeeping_runs "
                "(started_at, status, dry_run, ttl_days) "
                "VALUES (?, 'completed', 0, 30)",
                (recente,),
            )
            conn.execute(
                "INSERT INTO housekeeping_items "
                "(run_id, dominio, caminho_relativo, acao, criado_em) "
                "VALUES (?, 'performance', 'performance/latest.json', "
                "'removido', ?)",
                (int(cursor.lastrowid), recente),
            )
        with pytest.raises(SystemExit) as exc:
            self._executar_ops(
                monkeypatch,
                ops,
                [
                    "persistencia",
                    "restaurar",
                    str(backup.path),
                    "--confirmar",
                ],
            )
        assert exc.value.code == 1
        saida = capsys.readouterr()
        assert json.loads(saida.out)["sucesso"] is False
        assert "bloqueada" in saida.err.lower()

    def test_vacuum_sem_confirmar_recusa_sem_executar(
        self, tmp_path, monkeypatch, capsys
    ):
        from flowscope.infrastructure.persistence.maintenance_journal import (
            JournalManutencao,
        )

        runtime, _paths, ops = self._runtime(tmp_path)
        backups_antes = set(runtime.paths.backups_dir.glob("flowscope-*.db"))
        with pytest.raises(SystemExit) as exc:
            self._executar_ops(
                monkeypatch,
                ops,
                ["persistencia", "manutencao", "vacuum"],
            )
        assert exc.value.code == 1
        assert "confirmação" in capsys.readouterr().err
        assert set(
            runtime.paths.backups_dir.glob("flowscope-*.db")
        ) == backups_antes
        assert JournalManutencao(runtime.manager).ultimo_resultado("vacuum") is None

    def test_comandos_nao_aceitam_sql_livre_nem_extensoes(self):
        parser = build_parser()
        for extra in ("--sql", "--extensao", "--extension"):
            with pytest.raises(SystemExit):
                parser.parse_args(
                    ["persistencia", "diagnostico", extra, "select 1"]
                )
            with pytest.raises(SystemExit):
                parser.parse_args(
                    [
                        "persistencia",
                        "manutencao",
                        "checkpoint",
                        extra,
                        "select 1",
                    ]
                )
        ajuda = parser.format_help()
        assert "--sql" not in ajuda
        assert "extens" not in ajuda.lower()
