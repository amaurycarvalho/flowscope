"""Testes da persistência SQLite de fundamentos e direitos/obrigações."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from flowscope.application.fundamental_ports import SCHEMA_VERSION_FUNDAMENTOS
from flowscope.application.fundamental_ports import ObservacaoFundamental
from flowscope.application.migrar_direitos_obrigacoes import (
    MigrarDireitosObrigacoesUseCase,
)
from flowscope.application.migrar_fundamentos import MigrarFundamentosUseCase
from flowscope.application.renda_fixa.serializacao import carteira_para_dict
from flowscope.domain.fii import (
    AnaliseFundamental,
    ClasseRiscoFechamento,
    ClasseShorts,
    ClassificacaoAtivo,
    FonteClassificacao,
    Guidance,
    MetricasShort,
    SubTipoFii,
    TendenciaDividendo,
    TipoAtivo,
    UltimoDividendo,
)
from flowscope.domain.persistence import (
    DOMINIO_DIREITOS_OBRIGACOES,
    DOMINIO_FUNDAMENTOS,
)
from flowscope.domain.renda_fixa import (
    AusenciaFonte,
    CarteiraTitulos,
    DocumentoRelacionado,
    FonteTitulos,
    PapelTitulo,
    TipoTitulo,
    TituloAgregado,
    TituloRendaFixa,
)
from flowscope.infrastructure.cvm.renda_fixa_cache import RepositorioTitulosJson
from flowscope.infrastructure.fii.fundamental_history_store import (
    JsonFundamentalHistoryStore,
)
from flowscope.infrastructure.persistence.bootstrap import initialize_persistence
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
    PersistenceMigrationError,
)
from flowscope.infrastructure.persistence.fundamental_codecs import (
    RegistroFundamental,
    colunas_de_registro,
    payload_json_de_registro,
    payload_de_registro,
    projecao_de_registro,
    registro_de_analise,
    registro_de_legado,
    registro_de_payload,
)
from flowscope.infrastructure.persistence.fundamental_decimals import (
    FUNDAMENTAL_DECIMAL_FIELDS,
    default_fundamental_inventory,
    fundamental_codec,
)
from flowscope.infrastructure.persistence.fundamental_equivalence import (
    FundamentalEquivalenceValidator,
)
from flowscope.infrastructure.persistence.fundamental_gate import (
    GatedFundamentalHistoryStore,
)
from flowscope.infrastructure.persistence.fundamental_importers import (
    FundamentalLegacyImporter,
    importar_fundamentos_legado,
    registros_fundamento,
)
from flowscope.infrastructure.persistence.fundamental_migration import (
    FundamentalMigrationService,
)
from flowscope.infrastructure.persistence.fundamental_repository import (
    FundamentalHistoryRepository,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportBatch,
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.migrations.definitions import (
    default_migrations,
)
from flowscope.infrastructure.persistence.migrations.runner import (
    Migration,
    MigrationRunner,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.renda_fixa_codecs import (
    carteira_de_payload,
    carteira_para_dict as rights_para_dict,
    carteira_para_json,
)
from flowscope.infrastructure.persistence.renda_fixa_decimals import (
    RIGHTS_DECIMAL_FIELDS,
    default_rights_inventory,
    rights_codec,
)
from flowscope.infrastructure.persistence.renda_fixa_equivalence import (
    RendaFixaEquivalenceValidator,
)
from flowscope.infrastructure.persistence.renda_fixa_gate import (
    GatedTitulosRepository,
)
from flowscope.infrastructure.persistence.renda_fixa_importers import (
    DireitosLegacyImporter,
    importar_direitos_legado,
)
from flowscope.infrastructure.persistence.renda_fixa_migration import (
    DireitosObrigacoesMigrationService,
)
from flowscope.infrastructure.persistence.renda_fixa_repository import (
    TitulosSQLiteRepository,
)
from tests.test_infrastructure.test_fundamental_history_store import (
    _analise_completa,
    _analise_parcial,
)

_ROOT = Path(__file__).resolve().parents[3]
_AGORA = datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc)


class _Gate:
    def __init__(self, fonte: str = "legacy") -> None:
        self.fonte = fonte

    def active_source(self, domain: str) -> str:
        del domain
        return self.fonte


def _registro_legado(
    analise: AnaliseFundamental,
    *,
    schema_version: int = SCHEMA_VERSION_FUNDAMENTOS,
    completa: bool | None = None,
    parser_version: str | None = None,
    fetched_at: str = "2026-09-15T12:00:00+00:00",
) -> dict[str, object]:
    from flowscope.infrastructure.fii.fundamental_analysis_codec import (
        analise_para_dict,
    )
    from flowscope.application.fundamental_ports import observacao_completa

    return {
        "schema_version": schema_version,
        "completa": (
            observacao_completa(analise) if completa is None else completa
        ),
        "parser_version": parser_version,
        "fetched_at": fetched_at,
        "analise": analise_para_dict(analise),
    }


def _analise_bdr() -> AnaliseFundamental:
    base = _analise_completa()
    return replace(
        base,
        ticker="EXXO34",
        classificacao=ClassificacaoAtivo(
            ticker="EXXO34",
            tipo=TipoAtivo.BDR,
            sub_tipo=None,
            fonte=FonteClassificacao.SINTAXE,
        ),
        bdr_nivel="Nível II",
        nome_depositario="Banco B3",
        nome_empresa_bdr="Exxon Mobil",
        pais_origem="Estados Unidos",
    )


def _analise_com_guidance() -> AnaliseFundamental:
    return replace(
        _analise_completa(),
        guidance=Guidance(
            valor_min=Decimal("0.50"),
            valor_max=Decimal("0.60"),
            periodo="2026-09",
            data_relatorio=date(2026, 8, 20),
            caminho_pdf="docs/rg.pdf",
        ),
    )


def _carteira(ticker: str = "HGBS11", *, referencia: date | None = None) -> CarteiraTitulos:
    titulo = TituloRendaFixa(
        tipo=TipoTitulo.DEBENTURE,
        papel=PapelTitulo.OBRIGACAO,
        id="D1",
        chave_fonte="PETR27",
        rotulo="PETR27",
        emissor_legal="PETROBRAS",
        cnpj_emissor="33000167000101",
        codigos=("BRPETR27",),
        data_emissao=date(2020, 1, 1),
        data_vencimento=date(2030, 1, 1),
        quantidade=Decimal("1000"),
        valor=Decimal("1000.00"),
        saldo_devedor=Decimal("0"),
        ltv=Decimal("0.08355"),
        data_ltv=date(2026, 6, 30),
        documentos=(
            DocumentoRelacionado(
                descricao="Escritura",
                url="https://exemplo/doc",
                fonte="CVM",
                data="2026-01-01",
            ),
        ),
        fonte="FRE",
    )
    direito = replace(titulo, id="D2", papel=PapelTitulo.DIREITO, tipo=TipoTitulo.CRI)
    agregado = TituloAgregado(
        tipo=TipoTitulo.CDB,
        papel=PapelTitulo.DIREITO,
        valor=Decimal("0"),
        fonte="FII_INF_MENSAL",
        data_referencia=date(2025, 12, 1),
    )
    ausencia = AusenciaFonte(
        tipo=TipoTitulo.LCI,
        papel=PapelTitulo.OBRIGACAO,
        motivo="sem fonte pública",
    )
    return CarteiraTitulos(
        ticker=ticker,
        cnpj="11444777000161",
        tipo_ativo="fii",
        assinatura="sig-abc",
        parser_version="titulos-renda-fixa-v3",
        adquirido_em="2026-09-15T12:00:00+00:00",
        data_referencia=referencia or date(2026, 6, 30),
        fontes={
            "fre": FonteTitulos(
                data_referencia=date(2026, 6, 30),
                arquivo="fre.csv",
                hash="abc",
            )
        },
        obrigacoes=(titulo,),
        direitos=(direito,),
        agregados=(agregado,),
        ausencias=(ausencia,),
    )


def _seed_fundamentos(root: Path) -> None:
    destino = root / "fundamentos"
    destino.mkdir(parents=True, exist_ok=True)
    hgbs = {
        "observacoes": {
            "2026-09-04": _registro_legado(_analise_completa()),
            "2026-09-03": _registro_legado(
                _analise_parcial(), schema_version=2
            ),
            "2025-01-01": _registro_legado(
                replace(_analise_completa(), cotacao=Decimal("99.99")),
                schema_version=1,
            ),
        }
    }
    (destino / "HGBS11.json").write_text(json.dumps(hgbs), encoding="utf-8")


def _seed_direitos(root: Path) -> None:
    destino = root / "direitos-obrigacoes"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "HGBS11.json").write_text(
        json.dumps(carteira_para_dict(_carteira())),
        encoding="utf-8",
    )


@pytest.fixture
def ambiente(tmp_path: Path):
    _seed_fundamentos(tmp_path)
    _seed_direitos(tmp_path)
    paths = DataPaths.for_injected_cache(tmp_path)
    runtime = initialize_persistence(paths, app_version="test")
    return tmp_path, paths, runtime


class TestMatrizDecimalEtapa3:
    def test_inventarios_correspondem_ao_documento(self):
        documento = (_ROOT / "docs" / "misc" / "persistence.md").read_text(
            encoding="utf-8"
        )
        for inventory, specs in (
            (default_fundamental_inventory(), FUNDAMENTAL_DECIMAL_FIELDS),
            (default_rights_inventory(), RIGHTS_DECIMAL_FIELDS),
        ):
            matriz = {
                f"{item['table']}.{item['field']}": item
                for item in inventory.matrix()
            }
            esperados = {f"{spec.table}.{spec.field}" for spec in specs}
            assert set(matriz) == esperados
            for chave in esperados:
                assert f"`{chave}`" in documento
                entrada = matriz[chave]
                assert entrada["strategy"] in {
                    "integer_scaled",
                    "text_canonical",
                }
                assert entrada["unit"]
                assert entrada["rounding_policy"] == "none"

    def test_derivados_precisao_variavel_e_float_rejeitado(self):
        codec = fundamental_codec()
        texto = codec.encode(
            "fundamento_observacao",
            "p_ffo",
            Decimal("2.648305084745762711864406780"),
        )
        assert texto == "2.64830508474576271186440678"
        assert codec.decode(
            "fundamento_observacao", "p_ffo", texto
        ) == Decimal("2.648305084745762711864406780")
        with pytest.raises(PersistenceDecimalError):
            codec.encode("fundamento_observacao", "cotacao", 1.5)
        with pytest.raises(PersistenceDecimalError):
            codec.encode("fundamento_observacao", "cotacao", "1.234")
        with pytest.raises(PersistenceDecimalError):
            rights_codec().encode(
                "direitos_obrigacoes_snapshot", "titulo_valor", 1.5
            )


class TestCotacaoEPrecisaoFundamental:
    def test_cotas_com_sete_casas_preservadas_sem_arredondamento(self):
        codec = fundamental_codec()
        valor = Decimal("28828640.0000073")
        encoded = codec.encode("fundamento_observacao", "cotas", valor)
        assert encoded == 288286400000073
        assert codec.decode(
            "fundamento_observacao", "cotas", encoded
        ) == valor


class TestMigracoesEtapa3:
    def test_banco_vazio_idempotente_e_upgrade(self, tmp_path: Path):
        paths = DataPaths.for_injected_cache(tmp_path)
        antigas = default_migrations()[:6]
        inicial = initialize_persistence(
            paths, app_version="test", migrations=antigas
        )
        assert inicial.schema_version == 6
        atual = initialize_persistence(paths, app_version="test")
        assert atual.schema_version == 17
        assert atual.migrations.run() == ()
        with atual.manager.connection() as conn:
            tabelas = {
                str(linha[0])
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        assert {
            "fundamento_observacao",
            "direitos_obrigacoes_snapshot",
            "snapshot_analitico",
            "analise_resultado",
        } <= tabelas

    def test_migracao_invalida_faz_rollback(self, tmp_path: Path):
        paths = DataPaths.for_injected_cache(tmp_path)
        bad = Migration(
            id="0099_bad",
            version=99,
            description="inválida",
            sql="CREATE TABLE tmp_bad (id INTEGER); INSERT INTO nao_existe VALUES (1);",
        )
        with pytest.raises(PersistenceMigrationError):
            initialize_persistence(
                paths,
                app_version="test",
                migrations=(*default_migrations(), bad),
            )
        runtime = initialize_persistence(paths, app_version="test")
        assert runtime.schema_version == 17
        with runtime.manager.connection() as conn:
            existe = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tmp_bad'"
            ).fetchone()
        assert existe is None

    def test_fk_unicidade_e_null_vs_zero(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x', 'x')"
            )
            instrumento_id = conn.execute(
                "SELECT id FROM instrumento"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO fundamento_observacao "
                "(instrumento_id, data, schema_version, completa, payload_json) "
                "VALUES (?, '2026-09-04', 3, 1, '{}')",
                (instrumento_id,),
            )
            conn.execute(
                "INSERT INTO direitos_obrigacoes_snapshot "
                "(instrumento_id, payload_json, atualizado_em) VALUES (?, '{}', 'x')",
                (instrumento_id,),
            )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO fundamento_observacao "
                    "(instrumento_id, data, schema_version, completa, payload_json) "
                    "VALUES (9999, '2026-09-04', 3, 1, '{}')"
                )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO fundamento_observacao "
                    "(instrumento_id, data, schema_version, completa, payload_json) "
                    "VALUES (1, '2026-09-04', 3, 1, '{}')"
                )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO direitos_obrigacoes_snapshot "
                    "(instrumento_id, payload_json, atualizado_em) "
                    "VALUES (9999, '{}', 'x')"
                )
        repo = FundamentalHistoryRepository(runtime.manager)
        registro = registro_de_analise(
            "HGBS11",
            date(2026, 9, 4),
            replace(
                _analise_completa(),
                cotacao=None,
                metricas=replace(
                    _analise_completa().metricas,
                    dividend_yield=Decimal(0),
                ),
            ),
            now=lambda: _AGORA,
        )
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x', 'x')"
            )
            novo_id = conn.execute(
                "SELECT id FROM instrumento ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            repo.gravar_registro_em(conn, novo_id, registro)
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT cotacao, dividend_yield FROM fundamento_observacao "
                "WHERE instrumento_id = ? AND data = '2026-09-04'",
                (novo_id,),
            ).fetchone()
        assert linha[0] is None
        assert linha[1] == "0"


class TestCodecFundamento:
    def test_round_trip_exato_com_guidance(self):
        analise = _analise_com_guidance()
        registro = registro_de_analise(
            "HGBS11", date(2026, 9, 4), analise, now=lambda: _AGORA
        )
        reconstruido = registro_de_payload(
            payload_json_de_registro(registro),
            "HGBS11",
            date(2026, 9, 4),
        )
        assert reconstruido.analise == analise
        assert reconstruido.schema_version == SCHEMA_VERSION_FUNDAMENTOS
        assert reconstruido.completa is True
        assert reconstruido.fetched_at == _AGORA.isoformat()

    def test_classes_heterogeneas_e_versoes_antigas(self):
        registro = registro_de_legado(
            "HGBS11",
            "2026-09-04",
            _registro_legado(_analise_bdr(), schema_version=1, parser_version="bdr-1"),
        )
        assert registro.schema_version == 1
        assert registro.analise.classificacao.tipo is TipoAtivo.BDR
        assert registro.parser_version == "bdr-1"
        colunas = colunas_de_registro(registro)
        assert colunas["tipo_ativo"] == "bdr"

    def test_projecao_coerente_e_coercao_de_ausencia_zero(self):
        analise = replace(
            _analise_completa(),
            cotacao=None,
            metricas=replace(
                _analise_completa().metricas,
                dividend_yield=Decimal(0),
                ffo_yield=Decimal("0.08160000000000000000000000001"),
            ),
        )
        registro = registro_de_analise(
            "HGBS11", date(2026, 9, 4), analise, now=lambda: _AGORA
        )
        projecao = projecao_de_registro(registro)
        assert projecao["cotacao"] is None
        assert projecao["dividend_yield"] == "0"
        assert projecao["ffo_yield"] == "0.08160000000000000000000000001"
        payload = registro_de_payload(
            payload_json_de_registro(registro),
            "HGBS11",
            date(2026, 9, 4),
        )
        assert payload.analise.cotacao is None
        assert payload.analise.metricas.dividend_yield == Decimal(0)

    def test_float_rejeitado_na_projecao(self):
        analise = replace(_analise_completa(), cotacao=1.5)
        registro = registro_de_analise(
            "HGBS11", date(2026, 9, 4), analise, now=lambda: _AGORA
        )
        with pytest.raises(PersistenceDecimalError):
            projecao_de_registro(registro)


class TestRepositorioFundamentos:
    def _repo(self, runtime, **kwargs):
        return FundamentalHistoryRepository(
            runtime.manager, now=lambda: _AGORA, **kwargs
        )

    def test_registrar_obter_historico_datas_em_ou_antes(self, runtime):
        repo = self._repo(runtime)
        analise = _analise_completa()
        repo.registrar("HGBS11", date(2026, 9, 4), analise)
        repo.registrar("HGBS11", date(2026, 9, 2), _analise_completa())
        assert repo.obter("HGBS11", date(2026, 9, 4)) == analise
        assert repo.datas("HGBS11") == [date(2026, 9, 2), date(2026, 9, 4)]
        historico = repo.historico(
            "HGBS11", date(2026, 9, 1), date(2026, 9, 5)
        )
        assert [item.data for item in historico] == [
            date(2026, 9, 2),
            date(2026, 9, 4),
        ]
        assert repo.obter_em_ou_antes("HGBS11", date(2026, 9, 3)).cotacao == (
            analise.cotacao
        )
        assert repo.obter_em_ou_antes("VALE3", date(2026, 9, 4)) is None

    def test_r3b_janela_365_dias_e_arquivo_preservado(self, runtime):
        repo = self._repo(runtime)
        dentro = _AGORA.date() - timedelta(days=364)
        limite = _AGORA.date() - timedelta(days=365)
        expirada = _AGORA.date() - timedelta(days=366)
        for dia in (dentro, limite, expirada):
            repo.registrar("HGBS11", dia, _analise_completa())
        assert repo.obter("HGBS11", dentro) is not None
        assert repo.obter("HGBS11", limite) is not None
        assert repo.obter("HGBS11", expirada) is None
        assert expirada not in repo.datas("HGBS11")
        assert repo.historico("HGBS11", expirada, dentro)
        assert all(item.data >= limite for item in repo.historico("HGBS11", expirada, dentro))
        assert repo.obter_em_ou_antes("HGBS11", expirada) is None
        assert repo.contar_observacoes() == 3

    def test_read_through_so_versao_atual_e_historico_tolerante(self, runtime):
        repo = self._repo(runtime)
        antigo = registro_de_analise(
            "HGBS11",
            date(2026, 9, 4),
            _analise_completa(),
            schema_version=2,
            now=lambda: _AGORA,
        )
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x', 'x')"
            )
            instrumento_id = conn.execute(
                "SELECT id FROM instrumento ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO instrumento_alias "
                "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                "VALUES (?, 'ticker', 'HGBS11', 'TESTE', 'x', 'x')",
                (instrumento_id,),
            )
            repo.gravar_registro_em(conn, instrumento_id, antigo)
        assert repo.obter("HGBS11", date(2026, 9, 4)) is None
        historico = repo.historico(
            "HGBS11", date(2026, 9, 4), date(2026, 9, 4)
        )
        assert historico == [
            ObservacaoFundamental(
                ticker="HGBS11",
                data=date(2026, 9, 4),
                analise=_analise_completa(),
                schema_version=2,
            )
        ]

    def test_politica_falha_parcial_completa_bypass(self, runtime):
        repo = self._repo(runtime)
        repo.registrar(
            "HGBS11", date(2026, 9, 4), _analise_parcial()
        )
        repo.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        assert repo.obter("HGBS11", date(2026, 9, 4)) == _analise_completa()
        outra = replace(_analise_completa(), cotacao=Decimal("1"))
        repo.registrar("HGBS11", date(2026, 9, 4), outra)
        assert repo.obter("HGBS11", date(2026, 9, 4)) == _analise_completa()
        repo.registrar("HGBS11", date(2026, 9, 4), outra, force=True)
        assert repo.obter("HGBS11", date(2026, 9, 4)) == outra
        falha = replace(_analise_completa(), erro="falha total")
        repo.registrar("VALE3", date(2026, 9, 4), falha)
        assert repo.obter("VALE3", date(2026, 9, 4)) is None
        assert repo.contar_observacoes() == 1

    def test_escrita_atomica_registro_invalido_e_bdr(self, runtime):
        repo = self._repo(runtime)
        with pytest.raises(PersistenceDecimalError):
            repo.registrar(
                "HGBS11",
                date(2026, 9, 4),
                replace(_analise_completa(), cotacao=1.5),
            )
        assert repo.contar_observacoes() == 0
        repo.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE fundamento_observacao SET payload_json = '{invalido'"
            )
        assert repo.obter("HGBS11", date(2026, 9, 4)) is None
        assert repo.registrar(
            "HGBS11", date(2026, 9, 4), _analise_completa()
        ) is None
        assert repo.obter("HGBS11", date(2026, 9, 4)) == _analise_completa()
        antigo = FundamentalHistoryRepository(
            runtime.manager,
            now=lambda: _AGORA,
            bdr_parser_version="bdr-1",
        )
        antigo.registrar("EXXO34", date(2026, 9, 4), _analise_bdr())
        atual = self._repo(runtime)
        assert atual.obter("EXXO34", date(2026, 9, 4)) is None
        atual.registrar("EXXO34", date(2026, 9, 4), _analise_bdr())
        assert atual.obter("EXXO34", date(2026, 9, 4)) is not None


class TestRepositorioDireitos:
    def test_round_trip_fiel_e_cabecalho_tipado(self, runtime):
        repo = TitulosSQLiteRepository(
            runtime.manager, now=lambda: _AGORA
        )
        carteira = _carteira()
        repo.gravar(carteira)
        assert repo.ler("HGBS11") == carteira
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT parser_version, data_referencia, adquirido_em, "
                "assinatura, cnpj, tipo_ativo FROM direitos_obrigacoes_snapshot"
            ).fetchone()
        assert tuple(linha) == (
            "titulos-renda-fixa-v3",
            "2026-06-30",
            "2026-09-15T12:00:00+00:00",
            "sig-abc",
            "11444777000161",
            "fii",
        )

    def test_substituicao_atomica_sem_historico(self, runtime):
        repo = TitulosSQLiteRepository(
            runtime.manager, now=lambda: _AGORA
        )
        repo.gravar(_carteira(referencia=date(2026, 6, 30)))
        nova = _carteira(referencia=date(2026, 9, 30))
        repo.gravar(nova)
        assert repo.contar_snapshots() == 1
        assert repo.ler("HGBS11").data_referencia == date(2026, 9, 30)
        assert repo.ler("HGBS11").assinatura == "sig-abc"

    def test_ausencia_zero_e_atomicidade_em_falha(self, runtime):
        repo = TitulosSQLiteRepository(
            runtime.manager, now=lambda: _AGORA
        )
        carteira = _carteira()
        repo.gravar(carteira)
        invalido = replace(
            carteira,
            obrigacoes=(
                replace(carteira.obrigacoes[0], valor=1.5),
            ),
        )
        with pytest.raises(PersistenceDecimalError):
            repo.gravar(invalido)
        assert repo.ler("HGBS11") == carteira
        with runtime.manager.connection() as conn:
            payload_json = conn.execute(
                "SELECT payload_json FROM direitos_obrigacoes_snapshot"
            ).fetchone()[0]
        payload = carteira_de_payload(payload_json)
        assert payload.agregados[0].valor == Decimal(0)
        assert payload.obrigacoes[0].saldo_devedor == Decimal(0)
        assert payload.obrigacoes[0].ltv == Decimal("0.08355")
        assert "float" not in carteira_para_json(carteira)

    def test_registro_invalido_tratado_como_ausencia(self, runtime):
        repo = TitulosSQLiteRepository(runtime.manager)
        repo.gravar(_carteira())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE direitos_obrigacoes_snapshot SET payload_json = 'x'"
            )
        assert repo.ler("HGBS11") is None


class TestImportacaoFundamentos:
    def test_importacao_idempotente_fonte_intacta_e_relatorio(self, ambiente):
        root, _, runtime = ambiente
        antes = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        relatorios = importar_fundamentos_legado(runtime.manager, runtime.paths)
        assert len(relatorios) == 1
        relatorio = relatorios[0]
        assert relatorio.status == "completed"
        assert relatorio.records_inserted == 3
        assert relatorio.records_inconsistent == 0
        assert relatorio.as_dict()["identidade"] == {
            "alias_ativo": 0,
            "instrumento_minimo_criado": 1,
            "alias_historico": 0,
        }
        repo = FundamentalHistoryRepository(runtime.manager)
        assert repo.contar_observacoes() == 3
        assert repo.obter("HGBS11", date(2026, 9, 4)) == _analise_completa()
        historico = repo.historico(
            "HGBS11", date(2026, 9, 1), date(2026, 9, 5)
        )
        assert [item.schema_version for item in historico] == [2, 3]
        assert historico[0].analise.cotistas == 100000
        antiga = next(
            registro_de_payload(
                linha.payload_json, "HGBS11", date.fromisoformat(linha.data)
            )
            for linha in repo.listar_linhas()
            if linha.data == "2025-01-01"
        )
        assert antiga.analise.cotacao == Decimal("99.99")
        assert antiga.schema_version == 1
        repetido = importar_fundamentos_legado(runtime.manager, runtime.paths)
        assert repetido[0].records_inserted == 0
        assert repetido[0].records_updated == 0
        assert repetido[0].records_ignored == 3
        depois = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        assert depois == antes

    def test_identidade_i1_ativa_historica_e_minima(self, tmp_path: Path):
        (tmp_path / "fundamentos").mkdir()
        analise = _analise_completa()
        for ticker in ("PETR4", "VALE3", "NOVO3"):
            registro = replace(analise, ticker=ticker)
            (tmp_path / "fundamentos" / f"{ticker}.json").write_text(
                json.dumps(
                    {
                        "observacoes": {
                            "2026-09-04": _registro_legado(registro)
                        }
                    }
                ),
                encoding="utf-8",
            )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "INSERT INTO instrumento (criado_em, atualizado_em) VALUES ('x','x')"
            )
            ativo_id = conn.execute("SELECT id FROM instrumento").fetchone()[0]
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
        relatorio = importar_fundamentos_legado(
            runtime.manager, paths, batch_size=1
        )[0]
        assert relatorio.as_dict()["identidade"] == {
            "alias_ativo": 1,
            "alias_historico": 1,
            "instrumento_minimo_criado": 1,
        }
        repo = FundamentalHistoryRepository(runtime.manager)
        assert repo.resolver_instrumento("VALE3") == historico_id
        with runtime.manager.connection() as conn:
            aliases_vale = conn.execute(
                "SELECT COUNT(*) FROM instrumento_alias WHERE instrumento_id = ?",
                (historico_id,),
            ).fetchone()[0]
            novo_id = conn.execute(
                "SELECT f.instrumento_id FROM fundamento_observacao f "
                "JOIN instrumento_alias a "
                "ON a.instrumento_id = f.instrumento_id "
                "WHERE a.valor = 'NOVO3'"
            ).fetchone()[0]
            aliases_novo = conn.execute(
                "SELECT tipo, valor, fonte FROM instrumento_alias "
                "WHERE instrumento_id = ?",
                (novo_id,),
            ).fetchall()
            atributos = conn.execute(
                "SELECT categoria, mercado FROM instrumento WHERE id = ?",
                (novo_id,),
            ).fetchone()
        assert aliases_vale == 1
        assert [tuple(item) for item in aliases_novo] == [
            ("ticker", "NOVO3", "FUNDAMENTOS")
        ]
        assert tuple(atributos) == (None, None)

    def test_inconsistentes_nao_interrompem_e_retomada(self, tmp_path: Path):
        base = tmp_path / "fundamentos"
        base.mkdir()
        analise = _analise_completa()
        (base / "AAA1.json").write_text("{invalido", encoding="utf-8")
        (base / "BBB1.json").write_text(
            json.dumps(
                {
                    "observacoes": {
                        "2026-09-04": {
                            "schema_version": "x",
                            "analise": "x",
                        },
                        "2026-09-05": _registro_legado(
                            replace(analise, ticker="BBB1")
                        ),
                    }
                }
            ),
            encoding="utf-8",
        )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        relatorio = importar_fundamentos_legado(
            runtime.manager, paths, batch_size=1
        )[0]
        assert relatorio.records_inconsistent == 2
        assert relatorio.records_inserted == 1
        repo = FundamentalHistoryRepository(runtime.manager)
        assert repo.contar_observacoes() == 1

    def test_retomada_apos_falha_de_lote(self, tmp_path: Path):
        base = tmp_path / "fundamentos"
        base.mkdir()
        for ticker in ("AAA1", "BBB1"):
            (base / f"{ticker}.json").write_text(
                json.dumps(
                    {
                        "observacoes": {
                            "2026-09-04": _registro_legado(
                                replace(_analise_completa(), ticker=ticker)
                            )
                        }
                    }
                ),
                encoding="utf-8",
            )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = FundamentalHistoryRepository(runtime.manager)
        original = repo.gravar_registro_em
        chamadas = {"n": 0}

        def falhar_na_segunda(connection, instrumento_id, registro, *, force=False):
            chamadas["n"] += 1
            if chamadas["n"] == 2:
                raise RuntimeError("falha de lote simulada")
            return original(
                connection, instrumento_id, registro, force=force
            )

        repo.gravar_registro_em = falhar_na_segunda  # type: ignore[method-assign]
        importer = FundamentalLegacyImporter(runtime.manager, paths, repo)
        with pytest.raises(Exception):
            importer.importar(batch_size=1)
        assert repo.contar_observacoes() == 1
        with runtime.manager.connection() as conn:
            execucao = conn.execute(
                "SELECT status, checkpoint FROM import_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert execucao[0] == "failed"
        assert execucao[1] is not None
        repo.gravar_registro_em = original  # type: ignore[method-assign]
        relatorio = importer.importar(batch_size=1)[0]
        assert relatorio.records_inserted == 1
        assert repo.contar_observacoes() == 2


class TestEquivalenciaCutoverFundamentos:
    def test_validacao_reprova_divergencia_e_cutover_completo(self, ambiente):
        _, paths, runtime = ambiente
        repo = FundamentalHistoryRepository(runtime.manager)
        servico = FundamentalMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        caso = MigrarFundamentosUseCase(servico)
        resultado = caso.executar()
        assert resultado.sucesso is True
        assert servico.active_source() == "sqlite"
        assert resultado.backup_path is not None
        assert Path(resultado.backup_path).exists()
        assert resultado.validacao.passed is True
        assert len(resultado.importacoes) == 1
        repetido = caso.executar()
        assert repetido.sucesso is True
        assert repetido.reexecucao is True
        assert repetido.importacoes == ()
        rollback = caso.executar(rollback=True)
        assert rollback.sucesso is True
        assert servico.active_source() == "sqlite"
        assert repo.contar_observacoes() == 3

    def test_validacao_reprova_divergencia_bloqueia_cutover(self, ambiente):
        _, paths, runtime = ambiente
        repo = FundamentalHistoryRepository(runtime.manager)
        importar_fundamentos_legado(runtime.manager, paths)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE fundamento_observacao SET cotacao = cotacao + 1 "
                "WHERE data = '2026-09-04'"
            )
        relatorio = FundamentalEquivalenceValidator(repo, paths).validar()
        assert relatorio.passed is False
        assert any(
            check.name == "fundamentos_projecao" and not check.passed
            for check in relatorio.checks
        )
        servico = FundamentalMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        resultado = MigrarFundamentosUseCase(servico).executar()
        assert resultado.sucesso is False
        assert servico.active_source() == "legacy"

    def test_arranque_nao_importa_nem_altera_cutover(self, tmp_path: Path):
        _seed_fundamentos(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = FundamentalHistoryRepository(runtime.manager)
        servico = FundamentalMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        assert repo.contar_observacoes() == 0
        assert servico.active_source() == "legacy"


class TestImportacaoDireitos:
    def test_importacao_idempotente_fonte_intacta_e_preservacao(self, ambiente):
        root, paths, runtime = ambiente
        antes = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        relatorio = importar_direitos_legado(runtime.manager, paths)[0]
        assert relatorio.status == "completed"
        assert relatorio.records_inserted == 1
        assert relatorio.as_dict()["identidade"][
            "instrumento_minimo_criado"
        ] == 1
        repo = TitulosSQLiteRepository(runtime.manager)
        assert repo.ler("HGBS11") == _carteira()
        repetido = importar_direitos_legado(runtime.manager, paths)[0]
        assert repetido.records_inserted == 0
        assert repetido.records_ignored == 1
        depois = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        assert depois == antes

    def test_retomada_e_inconsistentes(self, tmp_path: Path):
        base = tmp_path / "direitos-obrigacoes"
        base.mkdir()
        (base / "ZZZ1.json").write_text("{invalido", encoding="utf-8")
        for ticker in ("AAA1", "BBB1"):
            (base / f"{ticker}.json").write_text(
                json.dumps(carteira_para_dict(_carteira(ticker))),
                encoding="utf-8",
            )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = TitulosSQLiteRepository(runtime.manager)
        original = repo.gravar_snapshot_em
        chamadas = {"n": 0}

        def falhar_na_segunda(connection, instrumento_id, carteira):
            chamadas["n"] += 1
            if chamadas["n"] == 2:
                raise RuntimeError("falha simulada")
            return original(connection, instrumento_id, carteira)

        repo.gravar_snapshot_em = falhar_na_segunda  # type: ignore[method-assign]
        importer = DireitosLegacyImporter(runtime.manager, paths, repo)
        with pytest.raises(Exception):
            importer.importar(batch_size=1)
        assert repo.contar_snapshots() == 1
        repo.gravar_snapshot_em = original  # type: ignore[method-assign]
        relatorio = importer.importar(batch_size=1)[0]
        assert relatorio.records_inserted == 1
        assert relatorio.records_inconsistent == 1
        assert repo.contar_snapshots() == 2


class TestEquivalenciaCutoverDireitos:
    def test_validacao_reprova_bloqueia_cutover_e_rollback(self, ambiente):
        _, paths, runtime = ambiente
        repo = TitulosSQLiteRepository(runtime.manager)
        importar_direitos_legado(runtime.manager, paths)
        servico = DireitosObrigacoesMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        caso = MigrarDireitosObrigacoesUseCase(servico)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE direitos_obrigacoes_snapshot SET assinatura = 'outra'"
            )
        relatorio = RendaFixaEquivalenceValidator(repo, paths).validar()
        assert relatorio.passed is False
        assert any(
            check.name == "direitos_cabecalho" and not check.passed
            for check in relatorio.checks
        )
        bloqueado = caso.executar()
        assert bloqueado.sucesso is False
        assert servico.active_source() == "legacy"
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE direitos_obrigacoes_snapshot SET assinatura = 'sig-abc'"
            )
        resultado = caso.executar()
        assert resultado.sucesso is True
        assert servico.active_source() == "sqlite"
        assert Path(resultado.backup_path).exists()
        assert caso.executar().reexecucao is True
        assert caso.executar(rollback=True).sucesso is True
        assert servico.active_source() == "sqlite"

    def test_gates_independentes(self, ambiente):
        _, paths, runtime = ambiente
        f_repo = FundamentalHistoryRepository(runtime.manager)
        d_repo = TitulosSQLiteRepository(runtime.manager)
        f_service = FundamentalMigrationService(
            runtime.manager, paths, runtime.backup, repo=f_repo
        )
        d_service = DireitosObrigacoesMigrationService(
            runtime.manager, paths, runtime.backup, repo=d_repo
        )
        assert MigrarFundamentosUseCase(f_service).executar().sucesso
        assert f_service.active_source() == "sqlite"
        assert d_service.active_source() == "legacy"
        assert MigrarDireitosObrigacoesUseCase(d_service).executar().sucesso
        assert d_service.active_source() == "sqlite"


class TestGatesConsumidoresEtapa3:
    def test_fundamental_gate_escolhe_fonte_sem_dual_write(self, tmp_path: Path):
        gate = _Gate("legacy")
        legacy = JsonFundamentalHistoryStore(
            cache_dir=tmp_path, now=lambda: _AGORA
        )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        sqlite = FundamentalHistoryRepository(
            runtime.manager, now=lambda: _AGORA
        )
        store = GatedFundamentalHistoryStore(
            gate=gate, legacy=legacy, sqlite=sqlite
        )
        store.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        assert legacy.obter("HGBS11", date(2026, 9, 4)) is not None
        assert sqlite.contar_observacoes() == 0
        gate.fonte = "sqlite"
        store.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        assert sqlite.contar_observacoes() == 1
        assert store.obter("HGBS11", date(2026, 9, 4)) == _analise_completa()
        caminho = tmp_path / "fundamentos" / "HGBS11.json"
        antes = caminho.read_bytes()
        store.registrar(
            "HGBS11",
            date(2026, 9, 5),
            replace(_analise_completa(), cotacao=Decimal("1")),
        )
        assert caminho.read_bytes() == antes

    def test_direitos_gate_escolhe_fonte_sem_dual_write(self, tmp_path: Path):
        gate = _Gate("legacy")
        legacy = RepositorioTitulosJson(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        sqlite = TitulosSQLiteRepository(
            runtime.manager, now=lambda: _AGORA
        )
        repo = GatedTitulosRepository(
            gate=gate, legacy=legacy, sqlite=sqlite
        )
        repo.gravar(_carteira())
        assert legacy.ler("HGBS11") == _carteira()
        assert sqlite.contar_snapshots() == 0
        gate.fonte = "sqlite"
        nova = _carteira(referencia=date(2026, 9, 30))
        repo.gravar(nova)
        assert sqlite.contar_snapshots() == 1
        assert repo.ler("HGBS11").data_referencia == date(2026, 9, 30)
        assert legacy.ler("HGBS11").data_referencia == date(2026, 6, 30)

    def test_composicao_gateada_e_painel_365_dias(self, tmp_path: Path):
        from flowscope.application.fundamental.evolucao import montar_series
        from flowscope.domain.cvm import FundIdentity  # noqa: F401
        from flowscope.infrastructure.cache import CacheManager
        from flowscope.presentation.composicao import montar_nucleo

        _seed_fundamentos(tmp_path)
        _seed_direitos(tmp_path)
        nucleo = montar_nucleo(CacheManager(cache_dir=tmp_path))
        assert nucleo.fundamental_migration.importar_legado()
        assert nucleo.fundamental_migration.validar_equivalencia().passed
        assert nucleo.fundamental_migration.executar_cutover()["active_source"] == "sqlite"
        assert nucleo.direitos_obrigacoes_migration.importar_legado()
        assert nucleo.direitos_obrigacoes_migration.validar_equivalencia().passed
        assert (
            nucleo.direitos_obrigacoes_migration.executar_cutover()[
                "active_source"
            ]
            == "sqlite"
        )
        historico = nucleo.history_store.historico(
            "HGBS11", date(2025, 1, 1), date(2026, 9, 4)
        )
        assert [item.data for item in historico] == [
            date(2026, 9, 3),
            date(2026, 9, 4),
        ]
        series = montar_series(historico)
        assert series[0].pontos[-1].valor == _analise_completa().cotacao
        assert nucleo.renda_fixa.consulta.executar("HGBS11") == _carteira()
        legado_antes = (tmp_path / "fundamentos" / "HGBS11.json").read_bytes()
        nucleo.history_store.registrar(
            "HGBS11",
            date(2026, 9, 6),
            replace(_analise_completa(), cotacao=Decimal("10")),
        )
        assert (tmp_path / "fundamentos" / "HGBS11.json").read_bytes() == legado_antes
        assert (
            nucleo.fundamental_repository.obter(
                "HGBS11", date(2026, 9, 6)
            ).cotacao
            == Decimal("10")
        )


class TestConsumidoresEtapa3:
    def test_use_case_fundamental_le_e_grava_no_sqlite(self, tmp_path: Path):
        from flowscope.application.fundamental_analysis import (
            FundamentalAnalysisUseCase,
        )
        from flowscope.application.fundamental_ports import (
            CAMPO_COTACAO,
            CampoFundamental,
        )

        class Repository:
            def obter_nome(self, ticker):
                return None

            def obter_proventos(self, ticker, reference_date):
                return []

            def obter_patrimonio(self, ticker, reference_date):
                return None

        class Fonte:
            def __init__(self, valor):
                self.valor = valor
                self.chamadas = 0

            def obter(self, ticker, reference_date):
                self.chamadas += 1
                return {CAMPO_COTACAO: CampoFundamental(Decimal(self.valor))}

        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = FundamentalHistoryRepository(
            runtime.manager, now=lambda: _AGORA
        )
        fonte = Fonte("10")
        caso = FundamentalAnalysisUseCase(
            Repository(), fundamental_provider=fonte, historico_store=repo
        )
        data = date(2026, 9, 4)
        resultado = caso.execute(["HGBS11"], data)
        assert resultado[0].cotacao == Decimal("10")
        assert fonte.chamadas == 1
        assert repo.obter("HGBS11", data).cotacao == Decimal("10")
        reutilizado = caso.execute(["HGBS11"], data)
        assert reutilizado[0].cotacao == Decimal("10")
        assert fonte.chamadas == 1
        atualizado = caso.execute(["HGBS11"], data, force_refresh=True)
        assert atualizado[0].cotacao == Decimal("10")
        assert fonte.chamadas == 2

    def test_direitos_apos_cutover_nao_le_legado(self, tmp_path: Path):
        gate = _Gate("legacy")
        legacy = RepositorioTitulosJson(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        sqlite = TitulosSQLiteRepository(
            runtime.manager, now=lambda: _AGORA
        )
        repo = GatedTitulosRepository(
            gate=gate, legacy=legacy, sqlite=sqlite
        )
        repo.gravar(_carteira())
        gate.fonte = "sqlite"
        repo.gravar(_carteira(referencia=date(2026, 9, 30)))
        (tmp_path / "direitos-obrigacoes" / "HGBS11.json").write_text(
            "{corrompido", encoding="utf-8"
        )
        from flowscope.application.renda_fixa import ConsultarTitulosUseCase

        carteira = ConsultarTitulosUseCase(repo).executar("HGBS11")
        assert carteira is not None
        assert carteira.data_referencia == date(2026, 9, 30)


class TestInterfaceImportador:
    def test_registros_legados_de_fundamentos_e_direitos(self, ambiente):
        root, paths, _ = ambiente
        registros = registros_fundamento(
            paths, root / "fundamentos" / "HGBS11.json"
        )
        assert len(registros) == 3
        assert {registro.natural_key for registro in registros} == {
            "HGBS11|2026-09-04",
            "HGBS11|2026-09-03",
            "HGBS11|2025-01-01",
        }
        from flowscope.infrastructure.persistence.renda_fixa_importers import (
            registro_direitos,
        )

        direitos = registro_direitos(
            paths, root / "direitos-obrigacoes" / "HGBS11.json"
        )
        assert len(direitos) == 1
        assert direitos[0].natural_key == "HGBS11"


class TestMetadadosEDatasValidasFundamental:
    def _repo(self, runtime, **kwargs):
        base = {"now": lambda: _AGORA}
        base.update(kwargs)
        return FundamentalHistoryRepository(runtime.manager, **base)

    def _completa(self, ticker: str = "HGBS11") -> AnaliseFundamental:
        return replace(_analise_completa(), ticker=ticker)

    def test_obter_com_metadados_e_compatibilidade_com_obter(self, runtime):
        repo = self._repo(runtime)
        repo.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        armazenada = repo.obter_com_metadados("HGBS11", date(2026, 9, 4))
        assert armazenada is not None
        assert armazenada.analise == _analise_completa()
        assert armazenada.fetched_at == _AGORA.isoformat()
        assert armazenada.completa is True
        assert armazenada.schema_version == SCHEMA_VERSION_FUNDAMENTOS
        assert repo.obter("HGBS11", date(2026, 9, 4)) == armazenada.analise
        assert repo.obter("HGBS11", date(2026, 9, 3)) is None
        assert repo.obter_com_metadados("HGBS11", date(2026, 9, 3)) is None

    def test_obter_com_metadados_fetched_at_ausente_e_invalido(self, runtime):
        repo = self._repo(runtime)
        repo.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE fundamento_observacao SET fetched_at = NULL"
            )
        ausente = repo.obter_com_metadados("HGBS11", date(2026, 9, 4))
        assert ausente is not None
        assert ausente.fetched_at is None
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE fundamento_observacao SET fetched_at = 'invalido'"
            )
        invalido = repo.obter_com_metadados("HGBS11", date(2026, 9, 4))
        assert invalido is not None
        assert invalido.fetched_at == "invalido"

    def test_datas_validas_intersecao_completa_parcial_e_ausente(self, runtime):
        repo = self._repo(runtime)
        dia_a = date(2026, 9, 1)
        dia_b = date(2026, 9, 2)
        dia_parcial = date(2026, 9, 3)
        repo.registrar("HGBS11", dia_a, self._completa("HGBS11"))
        repo.registrar("HGLG11", dia_a, self._completa("HGLG11"))
        repo.registrar("HGBS11", dia_b, self._completa("HGBS11"))
        repo.registrar("HGLG11", dia_b, self._completa("HGLG11"))
        repo.registrar("HGBS11", dia_parcial, _analise_parcial())
        repo.registrar("HGLG11", dia_parcial, self._completa("HGLG11"))
        assert repo.datas_com_cache_valido(["HGBS11", "HGLG11"]) == [
            dia_a,
            dia_b,
        ]
        assert repo.datas_com_cache_valido(["HGBS11", "VALE3"]) == []
        assert repo.datas_com_cache_valido([]) == []

    def test_datas_validas_ignoram_schema_retencao_futuro_corrupcao(self, runtime):
        repo = self._repo(runtime)
        valida = date(2026, 9, 1)
        corrompida = date(2026, 9, 2)
        antiga = date(2026, 9, 3)
        expirada = _AGORA.date() - timedelta(days=366)
        futura = _AGORA.date() + timedelta(days=1)
        repo.registrar("HGBS11", valida, self._completa("HGBS11"))
        repo.registrar("HGBS11", corrompida, self._completa("HGBS11"))
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE fundamento_observacao SET payload_json = '{invalido' "
                "WHERE data = ?",
                (corrompida.isoformat(),),
            )
        self._repo(runtime, schema_version=SCHEMA_VERSION_FUNDAMENTOS - 1).registrar(
            "HGBS11", antiga, self._completa("HGBS11")
        )
        repo.registrar("HGBS11", expirada, self._completa("HGBS11"))
        repo.registrar("HGBS11", futura, self._completa("HGBS11"))
        assert repo.datas_com_cache_valido(["HGBS11"]) == [valida]

    def test_consulta_de_datas_validas_usa_indice_da_tabela(self, runtime):
        consulta = (
            "SELECT data FROM fundamento_observacao "
            "WHERE completa = 1 AND schema_version = ? "
            "AND data >= ? AND data <= ? "
            "AND instrumento_id IN (?, ?) "
            "GROUP BY data HAVING COUNT(DISTINCT instrumento_id) = ? "
            "ORDER BY data"
        )
        with runtime.manager.connection() as conn:
            detalhes = " ".join(
                str(linha[3])
                for linha in conn.execute(
                    "EXPLAIN QUERY PLAN " + consulta,
                    (3, "2025-09-15", "2026-09-15", 1, 2, 2),
                ).fetchall()
            )
        assert "SEARCH fundamento_observacao USING INDEX" in detalhes
        assert "SCAN fundamento_observacao" not in detalhes

    def test_gate_delega_metadados_e_datas_validas(self, tmp_path: Path):
        gate = _Gate("legacy")
        legacy = JsonFundamentalHistoryStore(
            cache_dir=tmp_path, now=lambda: _AGORA
        )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        sqlite = FundamentalHistoryRepository(
            runtime.manager, now=lambda: _AGORA
        )
        store = GatedFundamentalHistoryStore(
            gate=gate, legacy=legacy, sqlite=sqlite
        )
        store.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        assert store.datas_com_cache_valido(["HGBS11"]) == [date(2026, 9, 4)]
        assert store.obter_com_metadados(
            "HGBS11", date(2026, 9, 4)
        ).fetched_at == _AGORA.isoformat()
        gate.fonte = "sqlite"
        assert store.datas_com_cache_valido(["HGBS11"]) == []
        assert store.obter_com_metadados("HGBS11", date(2026, 9, 4)) is None
        store.registrar("HGBS11", date(2026, 9, 4), _analise_completa())
        assert store.datas_com_cache_valido(["HGBS11"]) == [date(2026, 9, 4)]
        assert store.obter_com_metadados(
            "HGBS11", date(2026, 9, 4)
        ).fetched_at == _AGORA.isoformat()
