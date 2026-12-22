from __future__ import annotations

import json

import pytest

from flowscope.infrastructure.persistence.cutover import (
    CutoverService,
    EquivalenceCheck,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceBackupError,
    PersistenceCutoverError,
    PersistenceImportError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportBatch,
    ImportFramework,
    ImportRecord,
)


class FakeSource:
    def __init__(self, batches):
        self._batches = batches
        self.calls = []

    def batches(self, *, checkpoint, batch_size):
        self.calls.append((checkpoint, batch_size))
        iniciado = checkpoint is None
        for batch in self._batches:
            if not iniciado:
                if batch.checkpoint == checkpoint:
                    iniciado = True
                continue
            yield batch


class FakeWriter:
    def __init__(self, fail_on: str | None = None):
        self.fail_on = fail_on
        self.keys: list[str] = []

    def upsert(self, connection, record):
        self.keys.append(record.natural_key)
        if self.fail_on is not None and record.natural_key == self.fail_on:
            raise RuntimeError("falha simulada no escritor")
        existente = connection.execute(
            "SELECT 1 FROM fake_items WHERE chave = ?",
            (record.natural_key,),
        ).fetchone()
        connection.execute(
            "INSERT INTO fake_items (chave, payload, schema_version) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(chave) DO UPDATE SET payload = excluded.payload, "
            "schema_version = excluded.schema_version",
            (
                record.natural_key,
                json.dumps(record.payload, sort_keys=True),
                record.payload.get("schema_version"),
            ),
        )
        return "updated" if existente else "inserted"


def _criar_tabela_fake(manager):
    with manager.write_transaction() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS fake_items ("
            "chave TEXT PRIMARY KEY, payload TEXT NOT NULL, "
            "schema_version INTEGER)"
        )


def _executar(runtime, source, writer, **kwargs):
    _criar_tabela_fake(runtime.manager)
    framework = ImportFramework(runtime.manager, app_version="test")
    return framework.execute(
        domain="mercado",
        dataset="fechamentos",
        source_name="fixture.jsonl",
        data_type="cotacao",
        source=source,
        writer=writer,
        batch_size=2,
        **kwargs,
    )


class TestImportFramework:
    def test_importacao_idempotente_e_relatorio(self, runtime):
        registros = [
            ImportRecord("k1", {"valor": "10.50", "schema_version": 3}),
            ImportRecord("k2", {"valor": "20.00", "schema_version": 3}),
        ]
        source = FakeSource([ImportBatch(registros, "b1")])
        writer = FakeWriter()
        relatorio = _executar(runtime, source, writer)
        assert relatorio.status == "completed"
        assert relatorio.records_read == 2
        assert relatorio.records_inserted == 2
        assert relatorio.records_updated == 0
        assert relatorio.records_ignored == 0
        assert relatorio.records_inconsistent == 0
        assert relatorio.checkpoint == "b1"
        assert relatorio.finished_at is not None
        assert writer.keys == ["k1", "k2"]

        writer2 = FakeWriter()
        fonte2 = FakeSource([ImportBatch(registros, "b1")])
        novo = _executar(runtime, fonte2, writer2)
        assert novo.status == "completed"
        assert novo.records_read == 2
        assert novo.records_inserted == 0
        assert novo.records_ignored == 2
        assert writer2.keys == []
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM fake_items").fetchone()[0] == 2

    def test_fidelidade_da_fonte_e_proveniencia(self, runtime):
        payload = {
            "valor": "123.456",
            "data": "2026-02-03",
            "schema_version": 7,
        }
        record = ImportRecord("k1", payload)
        relatorio = _executar(
            runtime,
            FakeSource([ImportBatch([record], "b1")]),
            FakeWriter(),
        )
        assert relatorio.status == "completed"
        assert payload == {
            "valor": "123.456",
            "data": "2026-02-03",
            "schema_version": 7,
        }
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT payload, schema_version FROM fake_items WHERE chave = 'k1'"
            ).fetchone()
        assert json.loads(linha[0]) == payload
        assert linha[1] == 7

    def test_atualizacao_quando_hash_muda(self, runtime):
        _criar_tabela_fake(runtime.manager)
        framework = ImportFramework(runtime.manager)
        writer = FakeWriter()
        primeiro = framework.execute(
            domain="m",
            dataset="d",
            source_name="s",
            data_type="t",
            source=FakeSource([ImportBatch([ImportRecord("k", {"v": "1"})], "b1")]),
            writer=writer,
        )
        assert primeiro.records_inserted == 1
        writer2 = FakeWriter()
        segundo = framework.execute(
            domain="m",
            dataset="d",
            source_name="s",
            data_type="t",
            source=FakeSource([ImportBatch([ImportRecord("k", {"v": "2"})], "b1")]),
            writer=writer2,
        )
        assert segundo.records_updated == 1
        assert writer2.keys == ["k"]

    def test_falha_parcial_reverte_lote_e_marca_falha(self, runtime):
        registros = [
            ImportRecord("k1", {"schema_version": 1}),
            ImportRecord("k2", {"schema_version": 1}),
        ]
        source = FakeSource([ImportBatch(registros, "b1")])
        with pytest.raises(PersistenceImportError):
            _executar(runtime, source, FakeWriter(fail_on="k2"))
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM fake_items").fetchone()[0] == 0
            linha = conn.execute(
                "SELECT status, checkpoint, error_message FROM import_runs "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert linha[0] == "failed"
        assert linha[1] is None
        assert "falha simulada" in linha[2]

    def test_retomada_apos_falha_a_partir_do_checkpoint(self, runtime):
        _criar_tabela_fake(runtime.manager)
        batches = [
            ImportBatch(
                [ImportRecord("k1", {"v": "1"}), ImportRecord("k2", {"v": "2"})],
                "b1",
            ),
            ImportBatch(
                [ImportRecord("k3", {"v": "3"}), ImportRecord("k4", {"v": "4"})],
                "b2",
            ),
        ]
        framework = ImportFramework(runtime.manager)
        writer_falha = FakeWriter(fail_on="k3")
        with pytest.raises(PersistenceImportError):
            framework.execute(
                domain="m",
                dataset="d",
                source_name="s",
                data_type="t",
                source=FakeSource(batches),
                writer=writer_falha,
            )
        with runtime.manager.connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM fake_items").fetchone()[0] == 2
            linha = conn.execute(
                "SELECT status, checkpoint FROM import_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert linha == ("failed", "b1")

        source = FakeSource(batches)
        writer = FakeWriter()
        relatorio = framework.execute(
            domain="m",
            dataset="d",
            source_name="s",
            data_type="t",
            source=source,
            writer=writer,
        )
        assert source.calls[0][0] == "b1"
        assert writer.keys == ["k3", "k4"]
        assert relatorio.status == "completed"
        assert relatorio.records_read == 2
        assert relatorio.records_inserted == 2
        assert relatorio.checkpoint == "b2"
        with runtime.manager.connection() as conn:
            chaves = {
                linha[0]
                for linha in conn.execute("SELECT chave FROM fake_items")
            }
        assert chaves == {"k1", "k2", "k3", "k4"}

    def test_registro_de_inconsistencias_e_continuacao(self, runtime):
        registros = [
            ImportRecord("ruim", {"v": "x"}, errors=("campo obrigatório ausente",)),
            ImportRecord("", {"v": "y"}),
            ImportRecord("ok", {"v": "z"}),
        ]
        writer = FakeWriter()
        relatorio = _executar(
            runtime,
            FakeSource([ImportBatch(registros, "b1")]),
            writer,
        )
        assert relatorio.status == "completed"
        assert relatorio.records_read == 3
        assert relatorio.records_inconsistent == 2
        assert relatorio.records_inserted == 1
        assert writer.keys == ["ok"]
        assert any("ruim" in item for item in relatorio.inconsistencies)
        assert any("<sem-chave>" in item for item in relatorio.inconsistencies)

    def test_argumentos_invalidos_rejeitados(self, runtime):
        framework = ImportFramework(runtime.manager)
        with pytest.raises(PersistenceValidationError):
            framework.execute(
                domain="",
                dataset="d",
                source_name="s",
                data_type="t",
                source=FakeSource([]),
                writer=FakeWriter(),
            )
        with pytest.raises(PersistenceValidationError):
            framework.execute(
                domain="m",
                dataset="d",
                source_name="s",
                data_type="t",
                source=FakeSource([]),
                writer=FakeWriter(),
                batch_size=0,
            )


class TestCutover:
    def _servico(self, runtime):
        return CutoverService(
            runtime.manager, runtime.paths, runtime.backup
        )

    def test_validacao_vazia_reprovada(self):
        with pytest.raises(PersistenceValidationError):
            validate_equivalence([])

    def test_validacao_reprovada_bloqueia_cutover(self, runtime):
        servico = self._servico(runtime)
        relatorio = servico.validate_domain(
            "mercado",
            [EquivalenceCheck("contagem", False, "legado=2 banco=1")],
        )
        assert relatorio.passed is False
        assert relatorio.failures[0].name == "contagem"
        assert servico.active_source("mercado") == "legacy"
        with pytest.raises(PersistenceCutoverError):
            servico.cutover("mercado")

    def test_cutover_exige_backup_e_rollback_restaura_legado(self, runtime, tmp_path):
        servico = self._servico(runtime)
        legado = tmp_path / "noticias" / "a.html"
        legado.parent.mkdir(parents=True)
        legado.write_text("<html>original</html>", encoding="utf-8")
        conteudo_antes = legado.read_bytes()
        referencia = servico.legacy_reference(legado)
        assert referencia == "noticias/a.html"
        assert servico.resolve_legacy_reference(referencia) == legado.resolve()

        relatorio = servico.validate_domain(
            "mercado", [EquivalenceCheck("contagem", True)]
        )
        assert relatorio.passed is True
        resultado = servico.cutover("mercado")
        assert resultado.active_source == "sqlite"
        assert resultado.backup_path.exists()
        assert servico.active_source("mercado") == "sqlite"

        with runtime.manager.write_transaction() as conn:
            conn.execute("CREATE TABLE pos_cutover (id INTEGER)")
        servico.rollback("mercado")
        assert servico.active_source("mercado") == "legacy"
        with runtime.manager.connection() as conn:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert "pos_cutover" not in tabelas
        assert legado.read_bytes() == conteudo_antes
        with pytest.raises(PersistenceCutoverError):
            servico.cutover("mercado")

    def test_falha_de_backup_obrigatorio_bloqueia_cutover(self, runtime, monkeypatch):
        servico = self._servico(runtime)
        servico.validate_domain("mercado", [EquivalenceCheck("ok", True)])

        def falha(*_args, **_kwargs):
            raise PersistenceBackupError("sem espaco")

        monkeypatch.setattr(runtime.backup, "create_backup", falha)
        with pytest.raises(PersistenceCutoverError):
            servico.cutover("mercado")
        assert servico.active_source("mercado") == "legacy"

    def test_rollback_sem_cutover_ativo_rejeitado(self, runtime):
        servico = self._servico(runtime)
        with pytest.raises(PersistenceCutoverError):
            servico.rollback("mercado")
