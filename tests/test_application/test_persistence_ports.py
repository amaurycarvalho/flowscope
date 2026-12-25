from __future__ import annotations

import ast
from pathlib import Path

import pytest

from flowscope.application.persistence_ports import (
    BackupPort,
    IntegrityPort,
    PersistenceDiagnosticsPort,
    UnitOfWorkPort,
)


class _FakeUoW:
    def __init__(self):
        self.events = []

    def begin_write(self):
        self.events.append("begin")

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")

    def __enter__(self):
        self.events.append("enter")
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.rollback()
        self.events.append("exit")


class _UseCase:
    def __init__(self, uow, repositorio):
        self._uow = uow
        self._repo = repositorio

    def executar(self, valor):
        with self._uow as uow:
            uow.begin_write()
            self._repo.salvar(valor)
            uow.commit()


class TestPortasPersistencia:
    def test_fake_satisfaz_protocolo(self):
        assert isinstance(_FakeUoW(), UnitOfWorkPort)

    def test_aplicacao_controla_transacao(self):
        uow = _FakeUoW()
        salvos = []

        class Repo:
            def salvar(self, valor):
                salvos.append(valor)

        _UseCase(uow, Repo()).executar("a")
        assert salvos == ["a"]
        assert uow.events == ["enter", "begin", "commit", "exit"]

    def test_falha_reverte_transacao(self):
        uow = _FakeUoW()

        class Repo:
            def salvar(self, _valor):
                raise RuntimeError("falha")

        with pytest.raises(RuntimeError):
            _UseCase(uow, Repo()).executar("a")
        assert uow.events == ["enter", "begin", "rollback", "exit"]

    def test_sem_repositorio_crud_generico(self):
        fonte = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "flowscope"
            / "application"
            / "persistence_ports.py"
        ).read_text(encoding="utf-8")
        arvore = ast.parse(fonte)
        classes = {
            no.name: {item.name for item in no.body if isinstance(item, ast.FunctionDef)}
            for no in arvore.body
            if isinstance(no, ast.ClassDef)
        }
        assert classes["UnitOfWorkPort"] == {
            "begin_write",
            "commit",
            "rollback",
            "__enter__",
            "__exit__",
        }
        assert classes["BackupPort"] == {
            "create_backup",
            "restore_backup",
            "prune_backups",
        }
        assert classes["IntegrityPort"] == {"check"}
        assert classes["PersistenceDiagnosticsPort"] == {"snapshot"}
