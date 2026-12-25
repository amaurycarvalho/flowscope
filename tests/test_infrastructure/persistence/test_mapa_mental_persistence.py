"""Testes da persistência do mapa mental e das avaliações qualitativas."""

from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from flowscope.application.chat.mapa_mental import FonteMapaMental
from flowscope.application.chat.manifesto import assinatura_estado
from flowscope.application.chat.montar import MontarArvore
from flowscope.application.fundamental.qualitative import (
    QualitativeEvaluationProvider,
    aplicar_qualitativas,
)
from flowscope.application.migrar_avaliacoes_qualitativas import (
    MigrarAvaliacoesQualitativasUseCase,
)
from flowscope.application.migrar_mapa_mental import MigrarMapaMentalUseCase
from flowscope.domain.fundamental import DadosAvaliacao
from flowscope.domain.fundamental.qualitative import (
    AvaliacaoQualitativaIA,
    EvidenciaQualitativa,
)
from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    Evidencia,
    EvolucaoMapa,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
    TriagemNoticia,
    UnidadeInvestigacao,
)
from flowscope.domain.persistence import (
    DOMINIO_AVALIACOES_QUALITATIVAS,
    DOMINIO_MAPA_MENTAL,
    FONTE_ALIAS_AVALIACAO_QUALITATIVA,
    FONTE_ALIAS_MAPA_MENTAL,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.fundamental.qualitative_store import (
    DIRETORIO_QUALITATIVAS,
    JsonQualitativeEvaluationStore,
)
from flowscope.infrastructure.mind_map_codec import _mapa_para_dict
from flowscope.infrastructure.mind_map_store import (
    DIRETORIO_MIND_MAPS,
    JsonMindMapStore,
)
from flowscope.infrastructure.persistence.bootstrap import (
    initialize_persistence,
)
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceMigrationError,
)
from flowscope.infrastructure.persistence.mapa_mental_codecs import (
    MindMapCodec,
    QualitativeCodec,
)
from flowscope.infrastructure.persistence.mapa_mental_decimals import (
    MAPA_MENTAL_DECIMAL_FIELDS,
    default_mapa_mental_inventory,
    mapa_mental_codec,
    verificar_campos_obrigatorios,
)
from flowscope.infrastructure.persistence.mapa_mental_equivalence import (
    MindMapEquivalenceValidator,
    QualitativeEquivalenceValidator,
)
from flowscope.infrastructure.persistence.mapa_mental_gate import (
    GatedMindMapStore,
    GatedQualitativeEvaluationStore,
    SQLiteMindMapStore,
    SQLiteQualitativeEvaluationStore,
)
from flowscope.infrastructure.persistence.mapa_mental_importers import (
    DATASET_MAPAS,
    DATASET_QUALITATIVAS,
    MindMapLegacyImporter,
    QualitativeLegacyImporter,
    importar_mapas_legado,
    importar_qualitativas_legado,
)
from flowscope.infrastructure.persistence.mapa_mental_migration import (
    AvaliacoesQualitativasMigrationService,
    MapaMentalMigrationService,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)
from flowscope.infrastructure.persistence.migrations.definitions import (
    MIGRATION_MAPA_MENTAL_QUALITATIVAS,
    default_migrations,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    Migration,
    MigrationRunner,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.qualitativas_repository import (
    QualitativeEvaluationRepository,
)
from flowscope.presentation import cli_persistencia
from flowscope.presentation.composicao import montar_nucleo

_ROOT = Path(__file__).resolve().parents[3]
_REF = date(2026, 12, 19)


def _mapa(ticker: str = "PETR4", *, modelo: str = "modelo-a") -> MapaMental:
    evidencia = Evidencia(
        id_fonte="doc-1",
        tipo_fonte="documento",
        titulo="Fato",
        caminho_ou_url="fato.pdf",
        data="2026-12-01",
        trecho="trecho relevante",
    )
    evidencia_solida = Evidencia(
        id_fonte="sem-documento",
        tipo_fonte="noticia",
        titulo="Notícia",
        caminho_ou_url="https://exemplo/noticia",
        data="2026-12-02",
        trecho="outro trecho",
    )
    return MapaMental(
        ticker=ticker,
        prompt_version="3",
        modelo=modelo,
        criado_em="2026-12-18T10:00:00",
        atualizado_em="2026-12-18T10:05:00",
        fontes=(
            FonteMapa(
                chave="doc-1",
                tipo="documento",
                titulo="Fato",
                caminho="fato.pdf",
                data="2026-12-01",
                hash="abc",
                processado_em="2026-12-18T10:01:00",
            ),
        ),
        triagem_noticias=(
            TriagemNoticia(
                hash_noticia="h1",
                relevante=True,
                motivo="menciona ticker",
                triado_em="2026-12-18T10:02:00",
                prompt_version="3",
                modelo=modelo,
            ),
        ),
        investigacao=(
            UnidadeInvestigacao(
                id="u1",
                id_fonte="doc-1",
                hash_fonte="abc",
                pergunta="O que houve?",
                resposta="Fato relevante.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                certeza=Certeza.CONFIRMADA,
                evidencias=(evidencia,),
                lacunas=("lacuna",),
                novas_perguntas=("nova?",),
                rodada=1,
            ),
        ),
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                subgrupo="fato",
                titulo="Fato",
                texto="Descrição",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                confianca=0.9,
                materialidade=Materialidade.ALTA,
                horizonte=Horizonte.IMEDIATO,
                evidencias=(evidencia, evidencia_solida),
                premissas=("premissa",),
                condicoes_invalidacao=("condicao",),
                tags=("tag",),
                atualizado_em="2026-12-18",
            ),
        ),
        relacoes=(
            RelacaoMapa(
                id="r1",
                origem_id="e1",
                destino_id="e1",
                tipo=TipoRelacao.CAUSAL,
                sentido="positivo",
                descricao="descricao",
                certeza=Certeza.PROVAVEL,
                evidencias=(evidencia,),
            ),
        ),
        questoes_abertas=("Aberta?",),
        evolucao=(
            EvolucaoMapa(
                data="2026-12-18",
                elemento_id="e1",
                interpretacao_anterior="antes",
                nova_evidencia="agora",
                motivo="nova fonte",
            ),
        ),
    )


def _avaliacao(
    criterio: str = "moat",
    *,
    confianca: Decimal | None = Decimal("0.8500"),
    valor_rubrica: Decimal | None = Decimal("82.50"),
) -> AvaliacaoQualitativaIA:
    return AvaliacaoQualitativaIA(
        criterio=criterio,
        conclusao="Marca forte com vantagem de custo.",
        evidencias=(
            EvidenciaQualitativa(
                id_fonte="DOC-1",
                fonte="RI",
                trecho="página 10",
                data=date(2026, 12, 1),
            ),
        ),
        fontes=("RI",),
        data_referencia=date(2026, 12, 1),
        premissas=("Premissa",),
        confianca=confianca,
        limitacoes=("Limitação",),
        modelo="teste",
        prompt_version="v1",
        valor_rubrica=valor_rubrica,
        recomendacao="Comprar",
        contraditoria=False,
        valido_ate=date(2027, 12, 1),
    )


def _seed_mapa(root: Path, ticker: str, mapa: MapaMental | None = None) -> Path:
    pasta = root / DIRETORIO_MIND_MAPS
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"{ticker}.json"
    caminho.write_text(
        json.dumps(_mapa_para_dict(mapa or _mapa(ticker))),
        encoding="utf-8",
    )
    return caminho


def _avaliacao_para_legado(avaliacao: AvaliacaoQualitativaIA) -> dict:
    return {
        "criterio": avaliacao.criterio,
        "conclusao": avaliacao.conclusao,
        "evidencias": [
            {
                "id_fonte": item.id_fonte,
                "fonte": item.fonte,
                "trecho": item.trecho,
                "data": item.data.isoformat() if item.data else None,
            }
            for item in avaliacao.evidencias
        ],
        "fontes": list(avaliacao.fontes),
        "data_referencia": (
            avaliacao.data_referencia.isoformat()
            if avaliacao.data_referencia
            else None
        ),
        "premissas": list(avaliacao.premissas),
        "confianca": (
            str(avaliacao.confianca)
            if avaliacao.confianca is not None
            else None
        ),
        "limitacoes": list(avaliacao.limitacoes),
        "modelo": avaliacao.modelo,
        "prompt_version": avaliacao.prompt_version,
        "valor_rubrica": (
            str(avaliacao.valor_rubrica)
            if avaliacao.valor_rubrica is not None
            else None
        ),
        "recomendacao": avaliacao.recomendacao,
        "contraditoria": avaliacao.contraditoria,
        "valido_ate": (
            avaliacao.valido_ate.isoformat()
            if avaliacao.valido_ate
            else None
        ),
    }


def _seed_qualitativa(
    root: Path,
    ticker: str,
    avaliacoes: dict[str, AvaliacaoQualitativaIA] | None = None,
) -> Path:
    pasta = root / DIRETORIO_QUALITATIVAS
    pasta.mkdir(parents=True, exist_ok=True)
    itens = avaliacoes or {"moat": _avaliacao("moat")}
    caminho = pasta / f"{ticker}.json"
    caminho.write_text(
        json.dumps(
            {
                "avaliacoes": {
                    criterio: _avaliacao_para_legado(avaliacao)
                    for criterio, avaliacao in itens.items()
                }
            }
        ),
        encoding="utf-8",
    )
    return caminho


@pytest.fixture
def runtime(tmp_path: Path):
    paths = DataPaths.for_injected_cache(tmp_path)
    return initialize_persistence(paths, app_version="test")


class TestMatrizDecimalEtapa6:
    def test_inventario_corresponde_ao_documento(self) -> None:
        documento = (_ROOT / "docs" / "misc" / "persistence.md").read_text(
            encoding="utf-8"
        )
        inventory = default_mapa_mental_inventory()
        verificar_campos_obrigatorios(inventory)
        matriz = {
            f"{item['table']}.{item['field']}": item
            for item in inventory.matrix()
        }
        esperados = {
            f"{spec.table}.{spec.field}"
            for spec in MAPA_MENTAL_DECIMAL_FIELDS
        }
        assert set(matriz) == esperados
        for chave in esperados:
            assert f"`{chave}`" in documento
            assert matriz[chave]["rounding_policy"] == "none"

    def test_estrategias_decimal_e_float_rejeitado(self) -> None:
        codec = mapa_mental_codec()
        assert codec.encode(
            "mapa_mental_elemento", "confianca", 0.9
        ) == pytest.approx(0.9)
        assert codec.encode(
            "avaliacao_qualitativa", "confianca", Decimal("0.80")
        ) == "0.8"
        assert codec.decode(
            "avaliacao_qualitativa", "valor_rubrica", "82.50"
        ) == Decimal("82.5")
        with pytest.raises(PersistenceDecimalError):
            codec.encode("avaliacao_qualitativa", "confianca", 0.5)
        with pytest.raises(PersistenceDecimalError):
            codec.encode(
                "mapa_mental_elemento", "confianca", True
            )


class TestMigracaoEtapa6:
    def test_banco_vazio_upgrade_idempotente_e_checksum(self, tmp_path: Path) -> None:
        paths = DataPaths.for_injected_cache(tmp_path)
        antigo = initialize_persistence(
            paths, app_version="test", migrations=default_migrations()[:12]
        )
        assert antigo.schema_version == 12
        atual = initialize_persistence(paths, app_version="test")
        assert atual.schema_version == 18
        assert atual.migrations.run() == ()
        with atual.manager.connection() as conn:
            tabelas = {
                str(linha[0])
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            fts = {
                str(linha[0])
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE sql LIKE '%USING fts5%'"
                )
            }
        assert {
            "mapa_mental",
            "mapa_mental_fonte",
            "mapa_mental_elemento",
            "mapa_mental_relacao",
            "mapa_mental_evidencia",
            "mapa_mental_questao",
            "mapa_mental_evolucao",
            "avaliacao_qualitativa",
            "avaliacao_qualitativa_evidencia",
        } <= tabelas
        assert fts == {"documento_busca_fts"}
        alterada = Migration(
            id=MIGRATION_MAPA_MENTAL_QUALITATIVAS.id,
            version=MIGRATION_MAPA_MENTAL_QUALITATIVAS.version,
            description="alterada",
            sql=MIGRATION_MAPA_MENTAL_QUALITATIVAS.sql + "\n-- x\n",
        )
        migrations = tuple(
            alterada
            if m.id == MIGRATION_MAPA_MENTAL_QUALITATIVAS.id
            else m
            for m in default_migrations()
        )
        with pytest.raises(PersistenceMigrationError):
            MigrationRunner(atual.manager, migrations).run()

    def test_migracao_invalida_faz_rollback(self, tmp_path: Path) -> None:
        paths = DataPaths.for_injected_cache(tmp_path)
        ruim = Migration(
            id="0099_ruim",
            version=99,
            description="inválida",
            sql="CREATE TABLE parcial_mapa (id INTEGER); SELECT * FROM nao_existe;",
        )
        with pytest.raises(PersistenceMigrationError):
            initialize_persistence(
                paths,
                app_version="test",
                migrations=(*default_migrations(), ruim),
            )
        runtime = initialize_persistence(paths, app_version="test")
        assert runtime.schema_version == 18
        with runtime.manager.connection() as conn:
            existe = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='parcial_mapa'"
            ).fetchone()
        assert existe is None


class TestRepositorioMapaMental:
    def test_round_trip_fiel_sem_recalculo_e_projecoes(
        self, runtime
    ) -> None:
        repo = MindMapRepository(runtime.manager, now=lambda: _agora())
        mapa = _mapa()
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO documento (escopo, chave_estavel, tipo, ticker, "
                "criado_em, atualizado_em) VALUES "
                "('documentos:PETR4', 'doc-1', 'documento', 'PETR4', 'x', 'x')"
            )
            documento_id = int(
                conn.execute(
                    "SELECT id FROM documento WHERE chave_estavel = 'doc-1'"
                ).fetchone()[0]
            )
        repo.salvar(mapa)
        lido = repo.obter("PETR4")
        assert lido == mapa
        assert repo.tickers() == ["PETR4"]
        assert repo.codec.serializar(lido) == repo.codec.serializar(mapa)
        linha = repo.listar_mapas_brutos()[0]
        assert linha.instrumento_id is not None
        proj = repo.listar_projecoes(linha.id)
        assert len(proj["fontes"]) == 1
        assert len(proj["elementos"]) == 1
        assert len(proj["relacoes"]) == 1
        assert len(proj["questoes"]) == 1
        assert len(proj["evolucao"]) == 1
        evidencias = proj["evidencias"]
        assert len(evidencias) == 3
        mapa_doc = {
            (item[0], item[1], item[2]): item[9] for item in evidencias
        }
        assert mapa_doc[("elemento", "e1", 1)] == documento_id
        assert mapa_doc[("elemento", "e1", 2)] is None
        assert mapa_doc[("relacao", "r1", 1)] == documento_id
        bruta = next(
            item for item in evidencias if item[3] == "sem-documento"
        )
        assert bruta[6] == "https://exemplo/noticia"
        assert bruta[9] is None

    def test_reconstrucao_projecoes_e_registro_corrompido(self, runtime) -> None:
        repo = MindMapRepository(runtime.manager)
        repo.salvar(_mapa())
        linha = repo.listar_mapas_brutos()[0]
        antes = repo.listar_projecoes(linha.id)
        with runtime.manager.write_transaction() as conn:
            for tabela in (
                "mapa_mental_fonte",
                "mapa_mental_elemento",
                "mapa_mental_relacao",
                "mapa_mental_evidencia",
                "mapa_mental_questao",
                "mapa_mental_evolucao",
            ):
                conn.execute(f"DELETE FROM {tabela} WHERE mapa_id = ?", (linha.id,))
        assert repo.reconstruir_projecoes("PETR4") == 1
        assert repo.listar_projecoes(linha.id) == antes
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO mapa_mental (ticker, schema_version, "
                "hash_conteudo, payload_json) VALUES ('RUIM', 1, 'h', '{x')"
            )
        assert repo.obter("RUIM") is None
        assert repo.tickers() == ["PETR4"]

    def test_atomicidade_em_falha_de_projecao(self, runtime) -> None:
        repo = MindMapRepository(runtime.manager)
        repo.salvar(_mapa())
        linha = repo.listar_mapas_brutos()[0]
        antes = repo.listar_projecoes(linha.id)
        original = repo._inserir_elementos_em

        def falhar(*args, **kwargs):
            raise RuntimeError("falha simulada")

        repo._inserir_elementos_em = falhar  # type: ignore[method-assign]
        with pytest.raises(RuntimeError):
            repo.salvar(_mapa(modelo="modelo-b"))
        repo._inserir_elementos_em = original  # type: ignore[method-assign]
        assert repo.obter("PETR4") == _mapa()
        assert repo.listar_projecoes(linha.id) == antes

    def test_tokens_estado_e_identidade_i1(self, runtime) -> None:
        repo = MindMapRepository(runtime.manager, now=lambda: _agora())
        repo.salvar(_mapa("PETR4"))
        tokens = repo.tokens_estado()
        assert [ticker for ticker, _ in tokens] == ["PETR4"]
        assert repo.tokens_estado() == tokens
        repo.salvar(_mapa("PETR4", modelo="modelo-b"))
        assert repo.tokens_estado() != tokens
        with runtime.manager.connection() as conn:
            aliases = conn.execute(
                "SELECT tipo, valor, fonte FROM instrumento_alias "
                "WHERE valor = 'PETR4'"
            ).fetchall()
        assert [tuple(item) for item in aliases] == [
            ("ticker", "PETR4", FONTE_ALIAS_MAPA_MENTAL)
        ]
        assert repo.paths() == []
        assert "<sqlite>" in repo.caminho("petr4").as_posix()


class TestRepositorioQualitativas:
    def test_round_trip_exato_projecoes_e_ausencia(self, runtime) -> None:
        repo = QualitativeEvaluationRepository(runtime.manager)
        avaliacao = _avaliacao()
        repo.salvar("TEST3", avaliacao)
        lida = repo.obter_avaliacao("test3", "moat")
        assert lida == avaliacao
        assert lida.confianca == Decimal("0.85")
        assert lida.valor_rubrica == Decimal("82.5")
        linha = repo.listar_registros()[0]
        assert linha.confianca == "0.85"
        assert linha.valor_rubrica == "82.5"
        assert linha.instrumento_id is not None
        proj = repo.listar_evidencias(linha.id)
        assert proj == ((1, "DOC-1", "RI", "página 10", "2026-12-01"),)
        repo.salvar(
            "TEST3",
            _avaliacao("gestao", confianca=None, valor_rubrica=None),
        )
        ausente = repo.obter_avaliacao("TEST3", "gestao")
        assert ausente is not None and ausente.confianca is None
        assert ausente.valor_rubrica is None
        repo.salvar(
            "TEST3",
            _avaliacao("zero", confianca=Decimal("0"), valor_rubrica=Decimal("0")),
        )
        zero = repo.obter_avaliacao("TEST3", "zero")
        assert zero is not None
        assert zero.confianca == Decimal("0")
        assert zero.valor_rubrica == Decimal("0")
        with runtime.manager.connection() as conn:
            colunas = dict(
                conn.execute(
                    "SELECT criterio, confianca FROM avaliacao_qualitativa "
                    "WHERE ticker = 'TEST3'"
                ).fetchall()
            )
        assert colunas["gestao"] is None
        assert colunas["zero"] == "0"
        with runtime.manager.connection() as conn:
            aliases = conn.execute(
                "SELECT valor, fonte FROM instrumento_alias "
                "WHERE valor = 'TEST3'"
            ).fetchall()
        assert [tuple(item) for item in aliases] == [
            ("TEST3", FONTE_ALIAS_AVALIACAO_QUALITATIVA)
        ]

    def test_corrompido_ausente_reconstrucao_e_float_rejeitado(
        self, runtime
    ) -> None:
        repo = QualitativeEvaluationRepository(runtime.manager)
        repo.salvar("TEST3", _avaliacao())
        assert repo.obter_avaliacao("TEST3", "inexistente") is None
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE avaliacao_qualitativa SET payload_json = '{corrompido' "
                "WHERE ticker = 'TEST3' AND criterio = 'moat'"
            )
        assert repo.obter_avaliacao("TEST3", "moat") is None
        repo.salvar("TEST3", _avaliacao())
        linha = repo.listar_registros()[0]
        assert repo.reconstruir_projecoes("TEST3") == 1
        assert repo.listar_evidencias(linha.id) == (
            (1, "DOC-1", "RI", "página 10", "2026-12-01"),
        )
        with pytest.raises(PersistenceDecimalError):
            repo.salvar(
                "TEST3",
                _avaliacao("float", confianca=0.5),  # type: ignore[arg-type]
            )

    def test_provider_e_gate_legado_para_sqlite(self, tmp_path: Path, runtime) -> None:
        class Gate:
            fonte = "legacy"

            def active_source(self, domain: str) -> str:
                assert domain in (
                    DOMINIO_MAPA_MENTAL,
                    DOMINIO_AVALIACOES_QUALITATIVAS,
                )
                return self.fonte

        gate = Gate()
        legacy_store = JsonQualitativeEvaluationStore(tmp_path)
        repo = QualitativeEvaluationRepository(runtime.manager)
        gated = GatedQualitativeEvaluationStore(
            gate=gate,
            legacy=legacy_store,
            sqlite=SQLiteQualitativeEvaluationStore(repo),
        )
        assert isinstance(gated, QualitativeEvaluationProvider)
        avaliacao = _avaliacao()
        gated.salvar("TEST3", avaliacao)
        caminho = tmp_path / DIRETORIO_QUALITATIVAS / "TEST3.json"
        assert caminho.is_file()
        assert repo.contar() == 0
        assert gated.obter_avaliacao("TEST3", "moat") == avaliacao
        gate.fonte = "sqlite"
        antes = caminho.read_bytes()
        nova = _avaliacao(confianca=Decimal("0.90"))
        gated.salvar("TEST3", nova)
        assert gated.obter_avaliacao("TEST3", "moat") == nova
        assert repo.contar() == 1
        assert caminho.read_bytes() == antes
        caminho.write_text("{corrompido", encoding="utf-8")
        assert gated.obter_avaliacao("TEST3", "moat") == nova


def _agora():
    from datetime import UTC, datetime

    return datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


class TestGateMapaEChatTokens:
    def test_gate_antes_depois_sem_dual_write(self, tmp_path: Path, runtime) -> None:
        class Gate:
            fonte = "legacy"

            def active_source(self, domain: str) -> str:
                assert domain == DOMINIO_MAPA_MENTAL
                return self.fonte

        gate = Gate()
        legacy = JsonMindMapStore(tmp_path)
        repo = MindMapRepository(runtime.manager)
        gated = GatedMindMapStore(
            gate=gate, legacy=legacy, sqlite=SQLiteMindMapStore(repo)
        )
        assert gated.obter("PETR4") is None
        gated.salvar(_mapa())
        caminho = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
        assert caminho.is_file()
        assert repo.tickers() == []
        assert gated.obter("PETR4") == _mapa()
        gate.fonte = "sqlite"
        antes = caminho.read_bytes()
        novo = _mapa(modelo="modelo-b")
        gated.salvar(novo)
        assert gated.obter("PETR4") == novo
        assert repo.tickers() == ["PETR4"]
        assert caminho.read_bytes() == antes
        caminho.write_text("{corrompido", encoding="utf-8")
        assert gated.obter("PETR4") == novo
        assert gated.tokens_estado() == repo.tokens_estado()

    def test_tokens_invalidam_assinatura_e_estado_estavel(
        self, tmp_path: Path
    ) -> None:
        store = JsonMindMapStore(tmp_path)
        store.salvar(_mapa())
        fonte = FonteMapaMental(store)
        tokens = fonte.tokens_estado()
        arvore = MontarArvore([fonte]).montar(
            caminhos=store.paths(), tokens_estado=tokens
        )
        assinatura = arvore.assinatura
        assert assinatura == MontarArvore([fonte]).montar(
            caminhos=store.paths(), tokens_estado=fonte.tokens_estado()
        ).assinatura
        assert assinatura != assinatura_estado([], ["PETR4"])
        store.salvar(_mapa(modelo="modelo-b"))
        assert fonte.tokens_estado() != tokens
        nova = MontarArvore([fonte]).montar(
            caminhos=store.paths(), tokens_estado=fonte.tokens_estado()
        )
        assert nova.assinatura != assinatura

    def test_tokens_sqlite_mudam_ao_criar_ou_atualizar(self, runtime) -> None:
        repo = MindMapRepository(runtime.manager)
        store = SQLiteMindMapStore(repo)
        tokens_vazios = store.tokens_estado()
        store.salvar(_mapa())
        tokens = store.tokens_estado()
        assert tokens != tokens_vazios
        assert tokens == store.tokens_estado()
        store.salvar(_mapa(modelo="modelo-b"))
        assert store.tokens_estado() != tokens
        arvore = MontarArvore([FonteMapaMental(store)]).montar(
            tokens_estado=store.tokens_estado()
        )
        assert arvore.assinatura == MontarArvore(
            [FonteMapaMental(store)]
        ).montar(tokens_estado=store.tokens_estado()).assinatura


class TestImportadoresEtapa6:
    def test_importacao_idempotente_fonte_intacta_e_identidade(
        self, tmp_path: Path
    ) -> None:
        _seed_mapa(tmp_path, "PETR4")
        _seed_mapa(tmp_path, "VALE3")
        _seed_mapa(tmp_path, "NOVO3")
        caminho_q = _seed_qualitativa(tmp_path, "TEST3")
        antes = {
            p.relative_to(tmp_path): p.read_bytes()
            for p in tmp_path.rglob("*")
            if p.is_file() and "flowscope-data" not in p.parts
        }
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x','x')"
            )
            ativo_id = conn.execute(
                "SELECT id FROM instrumento"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                "VALUES (?, 'ticker', 'PETR4', 'B3', 'x', 'x')",
                (ativo_id,),
            )
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x','x')"
            )
            historico_id = conn.execute(
                "SELECT id FROM instrumento ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, "
                "vigente_desde, vigente_ate, criado_em) "
                "VALUES (?, 'ticker', 'VALE3', 'B3', 'x', 'x', 'y', 'x')",
                (historico_id,),
            )
        relatorios = importar_mapas_legado(
            runtime.manager, paths, batch_size=1
        )
        assert len(relatorios) == 1
        mapa_rel = relatorios[0]
        assert mapa_rel.dataset == DATASET_MAPAS
        assert mapa_rel.status == "completed"
        assert mapa_rel.records_inserted == 3
        assert mapa_rel.as_dict()["identidade"] == {
            "alias_ativo": 1,
            "alias_historico": 1,
            "instrumento_minimo_criado": 1,
        }
        mapa_repo = MindMapRepository(runtime.manager)
        assert mapa_repo.tickers() == ["NOVO3", "PETR4", "VALE3"]
        assert mapa_repo.obter("PETR4") == _mapa("PETR4")
        with runtime.manager.connection() as conn:
            aliases_novo = conn.execute(
                "SELECT a.tipo, a.valor, a.fonte FROM instrumento_alias a "
                "JOIN mapa_mental m ON m.instrumento_id = a.instrumento_id "
                "WHERE m.ticker = 'NOVO3'"
            ).fetchall()
        assert [tuple(item) for item in aliases_novo] == [
            ("ticker", "NOVO3", FONTE_ALIAS_MAPA_MENTAL)
        ]
        repetido = importar_mapas_legado(runtime.manager, paths)
        assert repetido[0].records_inserted == 0
        assert repetido[0].records_ignored == 3
        assert mapa_repo.tickers() == ["NOVO3", "PETR4", "VALE3"]
        qual_rel = importar_qualitativas_legado(
            runtime.manager, paths
        )[0]
        assert qual_rel.dataset == DATASET_QUALITATIVAS
        assert qual_rel.records_inserted == 1
        qual_repo = QualitativeEvaluationRepository(runtime.manager)
        assert qual_repo.obter_avaliacao("TEST3", "moat") == _avaliacao()
        qual_rep = importar_qualitativas_legado(
            runtime.manager, paths
        )[0]
        assert qual_rep.records_ignored == 1
        depois = {
            p.relative_to(tmp_path): p.read_bytes()
            for p in tmp_path.rglob("*")
            if p.is_file() and "flowscope-data" not in p.parts
        }
        assert depois == antes
        assert caminho_q.is_file()

    def test_corrompidos_inconsistentes_e_retomada(self, tmp_path: Path) -> None:
        pasta = tmp_path / DIRETORIO_MIND_MAPS
        pasta.mkdir(parents=True)
        (pasta / "AAA1.json").write_text("{invalido", encoding="utf-8")
        _seed_mapa(tmp_path, "BBB1")
        _seed_mapa(tmp_path, "CCC1")
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = MindMapRepository(runtime.manager)
        original = repo.gravar_em
        chamadas = {"n": 0}

        def falhar_na_segunda(conn, mapa, *, instrumento_id):
            chamadas["n"] += 1
            if chamadas["n"] == 2:
                raise RuntimeError("falha simulada")
            return original(conn, mapa, instrumento_id=instrumento_id)

        repo.gravar_em = falhar_na_segunda  # type: ignore[method-assign]
        importer = MindMapLegacyImporter(runtime.manager, paths, repo)
        with pytest.raises(Exception):
            importer.importar(batch_size=1)
        assert repo.tickers() == ["BBB1"]
        with runtime.manager.connection() as conn:
            execucao = conn.execute(
                "SELECT status, checkpoint, records_inconsistent "
                "FROM import_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert execucao[0] == "failed"
        assert execucao[1] is not None
        assert execucao[2] == 1
        repo.gravar_em = original  # type: ignore[method-assign]
        relatorio = importer.importar(batch_size=1)[0]
        assert relatorio.records_inserted == 1
        assert relatorio.records_inconsistent == 0
        assert repo.tickers() == ["BBB1", "CCC1"]

    def test_qualitativas_corrompidas_inconsistentes_e_retomada(
        self, tmp_path: Path
    ) -> None:
        pasta = tmp_path / DIRETORIO_QUALITATIVAS
        pasta.mkdir(parents=True)
        (pasta / "AAA1.json").write_text("{invalido", encoding="utf-8")
        _seed_qualitativa(
            tmp_path,
            "BBB1",
            {
                "moat": _avaliacao("moat"),
                "invalida": AvaliacaoQualitativaIA(
                    criterio="invalida",
                    conclusao="",
                    evidencias=(),
                    fontes=(),
                    data_referencia=None,
                ),
            },
        )
        _seed_qualitativa(tmp_path, "CCC1", {"moat": _avaliacao("moat")})
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = QualitativeEvaluationRepository(runtime.manager)
        original = repo.gravar_em
        chamadas = {"n": 0}

        def falhar_na_segunda(conn, ticker, criterio, avaliacao, *, instrumento_id):
            chamadas["n"] += 1
            if chamadas["n"] == 2:
                raise RuntimeError("falha simulada")
            return original(
                conn,
                ticker,
                criterio,
                avaliacao,
                instrumento_id=instrumento_id,
            )

        repo.gravar_em = falhar_na_segunda  # type: ignore[method-assign]
        importer = QualitativeLegacyImporter(runtime.manager, paths, repo)
        with pytest.raises(Exception):
            importer.importar(batch_size=1)
        assert repo.contar() == 1
        with runtime.manager.connection() as conn:
            falha = conn.execute(
                "SELECT records_inconsistent FROM import_runs "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert falha[0] >= 1
        repo.gravar_em = original  # type: ignore[method-assign]
        relatorio = importer.importar(batch_size=1)[0]
        assert relatorio.records_inserted == 1
        assert repo.contar() == 2


class TestEquivalenciaCutoverEtapa6:
    def _servicos(self, tmp_path: Path, runtime):
        paths = DataPaths.for_injected_cache(tmp_path)
        mapa_repo = MindMapRepository(runtime.manager)
        qual_repo = QualitativeEvaluationRepository(runtime.manager)
        mapa = MapaMentalMigrationService(
            runtime.manager, paths, runtime.backup, repo=mapa_repo
        )
        qual = AvaliacoesQualitativasMigrationService(
            runtime.manager, paths, runtime.backup, repo=qual_repo
        )
        return paths, mapa, qual, mapa_repo, qual_repo

    def test_cutover_completo_reexecucao_rollback_e_independencia(
        self, tmp_path: Path
    ) -> None:
        _seed_mapa(tmp_path, "PETR4")
        _seed_qualitativa(tmp_path, "TEST3")
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        _, mapa, qual, mapa_repo, qual_repo = self._servicos(tmp_path, runtime)
        caso_mapa = MigrarMapaMentalUseCase(mapa)
        caso_qual = MigrarAvaliacoesQualitativasUseCase(qual)
        resultado = caso_mapa.executar()
        assert resultado.sucesso is True
        assert resultado.dominio == DOMINIO_MAPA_MENTAL
        assert mapa.active_source() == "sqlite"
        assert resultado.backup_path and Path(resultado.backup_path).exists()
        assert resultado.validacao is not None
        assert resultado.validacao.passed is True
        assert len(resultado.importacoes) == 1
        assert qual.active_source() == "legacy"
        assert qual_repo.contar() == 0
        repetido = caso_mapa.executar()
        assert repetido.reexecucao is True
        assert repetido.importacoes == ()
        assert mapa_repo.tickers() == ["PETR4"]
        resultado_qual = caso_qual.executar()
        assert resultado_qual.sucesso is True
        assert qual.active_source() == "sqlite"
        assert qual_repo.contar() == 1
        rollback = caso_qual.executar(rollback=True)
        assert rollback.sucesso is True
        assert qual.active_source() == "sqlite"
        assert mapa.active_source() == "sqlite"
        assert qual_repo.contar() == 1
        rollback_mapa = caso_mapa.executar(rollback=True)
        assert rollback_mapa.sucesso is True
        assert mapa.active_source() == "sqlite"

    def test_divergencia_bloqueia_cutover_e_ausencia_versus_vazio(
        self, tmp_path: Path
    ) -> None:
        _seed_mapa(tmp_path, "PETR4")
        _seed_qualitativa(tmp_path, "TEST3")
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        _, mapa, qual, mapa_repo, qual_repo = self._servicos(tmp_path, runtime)
        importar_mapas_legado(runtime.manager, paths)
        importar_qualitativas_legado(runtime.manager, paths)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE mapa_mental_elemento SET texto = 'divergente'"
            )
            conn.execute(
                "UPDATE avaliacao_qualitativa SET confianca = '0.9'"
            )
        rel_mapa = MindMapEquivalenceValidator(mapa_repo, paths).validar()
        assert rel_mapa.passed is False
        assert {
            "mapas_elementos",
            "mapas_projecoes",
        } <= {check.name for check in rel_mapa.failures}
        rel_qual = QualitativeEquivalenceValidator(qual_repo, paths).validar()
        assert rel_qual.passed is False
        assert "qualitativas_decimais" in {
            check.name for check in rel_qual.failures
        }
        caso = MigrarMapaMentalUseCase(mapa)
        resultado = caso.executar()
        assert resultado.sucesso is False
        assert mapa.active_source() == "legacy"
        caso_q = MigrarAvaliacoesQualitativasUseCase(qual)
        resultado_q = caso_q.executar()
        assert resultado_q.sucesso is False
        assert qual.active_source() == "legacy"
        vazio = tmp_path / "vazio"
        vazio.mkdir()
        paths_vazios = DataPaths.for_injected_cache(vazio)
        runtime_vazio = initialize_persistence(paths_vazios, app_version="test")
        mapa_vazio = MindMapRepository(runtime_vazio.manager)
        qual_vazio = QualitativeEvaluationRepository(runtime_vazio.manager)
        mapa_vazio.salvar(_mapa())
        qual_vazio.salvar("TEST3", _avaliacao())
        assert (
            MindMapEquivalenceValidator(mapa_vazio, paths_vazios)
            .validar()
            .passed
            is False
        )
        rel_q_vazia = QualitativeEquivalenceValidator(
            qual_vazio, paths_vazios
        ).validar()
        assert rel_q_vazia.passed is False
        assert "qualitativas_contagem" in {
            check.name for check in rel_q_vazia.failures
        }

    def test_arranque_nao_importa_nem_altera_cutover(self, tmp_path: Path) -> None:
        _seed_mapa(tmp_path, "PETR4")
        _seed_qualitativa(tmp_path, "TEST3")
        nucleo = montar_nucleo(CacheManager(cache_dir=tmp_path))
        assert nucleo.mapa_mental_repository.tickers() == []
        assert nucleo.qualitative_repository.contar() == 0
        assert nucleo.mapa_mental_migration.active_source() == "legacy"
        assert (
            nucleo.avaliacoes_qualitativas_migration.active_source()
            == "legacy"
        )
        with nucleo.persistence.manager.connection() as conn:
            total = conn.execute(
                "SELECT COUNT(*) FROM cutover_state"
            ).fetchone()[0]
        assert total == 0

    def test_composicao_gateada_preserva_consumidores_antes_e_depois(
        self, tmp_path: Path
    ) -> None:
        _seed_mapa(tmp_path, "PETR4")
        caminho_q = _seed_qualitativa(tmp_path, "TEST3")
        nucleo = montar_nucleo(CacheManager(cache_dir=tmp_path))
        assert isinstance(nucleo.mapa_mental.store, GatedMindMapStore)
        assert isinstance(
            nucleo.fundamental_qualitative_provider,
            GatedQualitativeEvaluationStore,
        )
        assert nucleo.mapa_mental.store.obter("PETR4") == _mapa()
        antes_q = nucleo.fundamental_qualitative_provider.obter_avaliacao(
            "TEST3", "moat"
        )
        assert antes_q == _avaliacao()
        assert nucleo.mapa_mental_migration.importar_legado()
        assert nucleo.mapa_mental_migration.validar_equivalencia().passed
        assert (
            nucleo.mapa_mental_migration.executar_cutover()["active_source"]
            == "sqlite"
        )
        assert (
            nucleo.avaliacoes_qualitativas_migration.importar_legado()
        )
        assert (
            nucleo.avaliacoes_qualitativas_migration.validar_equivalencia().passed
        )
        assert (
            nucleo.avaliacoes_qualitativas_migration.executar_cutover()[
                "active_source"
            ]
            == "sqlite"
        )
        assert nucleo.mapa_mental.store.obter("PETR4") == _mapa()
        assert (
            nucleo.fundamental_qualitative_provider.obter_avaliacao(
                "TEST3", "moat"
            )
            == antes_q
        )
        caminho_mapa = tmp_path / DIRETORIO_MIND_MAPS / "PETR4.json"
        antes_mapa = caminho_mapa.read_bytes()
        antes_q_bytes = caminho_q.read_bytes()
        nucleo.mapa_mental.store.salvar(_mapa(modelo="modelo-novo"))
        nucleo.fundamental_qualitative_provider.salvar(
            "TEST3", _avaliacao(confianca=Decimal("0.91"))
        )
        assert caminho_mapa.read_bytes() == antes_mapa
        assert caminho_q.read_bytes() == antes_q_bytes
        assert nucleo.mapa_mental_repository.tickers() == ["PETR4"]
        assert nucleo.qualitative_repository.contar() == 1
        caminho_mapa.write_text("{corrompido", encoding="utf-8")
        caminho_q.write_text("{corrompido", encoding="utf-8")
        assert (
            nucleo.mapa_mental.store.obter("PETR4").modelo == "modelo-novo"
        )
        assert (
            nucleo.fundamental_qualitative_provider.obter_avaliacao(
                "TEST3", "moat"
            ).confianca
            == Decimal("0.91")
        )

    def test_dados_qualitativos_iguais_no_motor_antes_e_depois(
        self, tmp_path: Path, runtime
    ) -> None:
        _seed_qualitativa(tmp_path, "TEST3")
        paths = DataPaths.for_injected_cache(tmp_path)
        qual_repo = QualitativeEvaluationRepository(runtime.manager)
        legacy = JsonQualitativeEvaluationStore(tmp_path)
        dados = DadosAvaliacao(
            ticker="TEST3",
            tipo="ACAO",
            data_referencia=_REF,
            preco=Decimal("10"),
        )
        antes = aplicar_qualitativas(dados, legacy)
        importar_qualitativas_legado(runtime.manager, paths)
        gated = GatedQualitativeEvaluationStore(
            gate=_GateFixo("sqlite"),
            legacy=legacy,
            sqlite=SQLiteQualitativeEvaluationStore(qual_repo),
        )
        depois = aplicar_qualitativas(dados, gated)
        assert depois == antes
        assert depois.moat == Decimal("82.5")


class _GateFixo:
    def __init__(self, fonte: str) -> None:
        self.fonte = fonte

    def active_source(self, domain: str) -> str:
        assert domain == DOMINIO_AVALIACOES_QUALITATIVAS
        return self.fonte


class TestCLIPersistenciaEtapa6:
    @pytest.mark.parametrize(
        "operacao",
        ["migrar-mapa-mental", "migrar-avaliacoes-qualitativas"],
    )
    def test_parser_registra_subcomandos(self, operacao: str) -> None:
        from flowscope.presentation.cli import build_parser

        parsed = build_parser().parse_args(
            ["persistencia", operacao, "--pretty"]
        )
        assert parsed.operacao == operacao
        assert parsed.pretty is True
        assert not hasattr(parsed, "rollback")

    def test_cli_sucesso_reexecucao_e_relatorio(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        _seed_mapa(tmp_path, "PETR4")
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        servico = MapaMentalMigrationService(
            runtime.manager, paths, runtime.backup
        )
        monkeypatch.setattr(
            cli_persistencia,
            "_montar_servico",
            lambda *_args, **_kwargs: servico,
        )
        args = argparse.Namespace(
            comando="persistencia",
            operacao="migrar-mapa-mental",
            pretty=False,
        )
        cli_persistencia.executar_persistencia(args)
        payload = json.loads(capsys.readouterr().out)
        assert payload["sucesso"] is True
        assert payload["dominio"] == DOMINIO_MAPA_MENTAL
        assert payload["estado"] == "sqlite"
        assert payload["backup_path"]
        cli_persistencia.executar_persistencia(args)
        repetido = json.loads(capsys.readouterr().out)
        assert repetido["reexecucao"] is True
        assert repetido["importacoes"] == []
        cli_persistencia.executar_persistencia(args)
        repetido_novamente = json.loads(capsys.readouterr().out)
        assert repetido_novamente["sucesso"] is True
        assert repetido_novamente["estado"] == "sqlite"
        assert servico.active_source() == "sqlite"
