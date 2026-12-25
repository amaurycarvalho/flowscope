from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from flowscope.application.migrar_mercado import (
    MigrarMercadoUseCase,
    ResultadoValidacao,
)
from flowscope.domain.b3 import B3Fund
from flowscope.domain.entities import TradeDay
from flowscope.domain.index_history import IndexClose
from flowscope.domain.market import (
    DOMINIO_MERCADO,
    CarteiraItem,
    ProventoRegistro,
)
from flowscope.domain.value_objects import Price, Ticker, Volume
from flowscope.infrastructure.b3.emprestimos import B3ShortInterestSource
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import ResolucaoCandidato
from flowscope.infrastructure.b3.repository import B3DataRepository
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.fii.b3_fundamental_repository import (
    B3FundamentalRepository,
)
from flowscope.infrastructure.fii.fundamentus.dividend_provider import (
    FundamentusDividendHistoryProvider,
)
from flowscope.infrastructure.persistence.bootstrap import (
    initialize_persistence,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
)
from flowscope.infrastructure.persistence.market_codecs import (
    dividendo_consolidado_de_linha,
    fund_identity_record_de_linha,
    trade_day_de_linha,
)
from flowscope.infrastructure.persistence.market_decimals import (
    MARKET_DECIMAL_FIELDS,
    default_market_inventory,
    market_codec,
)
from flowscope.infrastructure.persistence.market_equivalence import (
    MarketEquivalenceValidator,
)
from flowscope.infrastructure.persistence.market_importers import (
    importar_mercado_legado,
)
from flowscope.infrastructure.persistence.market_migration import (
    MarketMigrationService,
)
from flowscope.infrastructure.persistence.market_repositories import (
    MarketRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_ROOT = Path(__file__).resolve().parents[3]
_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


class _Gate:
    def __init__(self, fonte: str = "sqlite") -> None:
        self._fonte = fonte

    def active_source(self: _Gate, domain: str) -> str:
        del domain
        return self._fonte


def _trade(
    ticker: str = "PETR4",
    data: date = date(2026, 6, 25),
    last: str = "28.90",
) -> TradeDay:
    return TradeDay(
        date=data,
        ticker=Ticker(ticker),
        segment="CASH",
        min_price=Price("28.50"),
        max_price=Price("29.10"),
        avg_price=Price("28.80"),
        last_price=Price(last),
        trades_qty=Volume(15000),
        fin_vol=Decimal("432000"),
        fin_instr_qty=15000,
    )


def _seed_legacy(root: Path) -> None:
    (root / "2026-06-25.csv").write_text(
        "RptDt;TckrSymb;SgmtNm;MinPric;MaxPric;TradAvrgPric;LastPric;"
        "TradQty;NtlFinVol;FinInstrmQty\n"
        "2026-06-25;PETR4;CASH;28,50;29,10;28,80;28,90;15000;432000;15000\n"
        "2026-06-25;VALE3;CASH;62,10;63,50;62,80;62,50;8000;502400;8000\n",
        encoding="utf-8",
    )
    (root / "fund_identity").mkdir()
    (root / "fund_identity" / "ALZR11.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "ticker": "ALZR11",
                "id_fnet": "20294",
                "primary_id": "870",
                "name": "ALIANZA TRUST",
                "trading_name": "28.737.771/0001-85",
                "cnpj": "28737771000185",
                "type_fund": "FII",
                "updated_at": "2026-09-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    agora = datetime.now(UTC).isoformat()
    (root / "portfolio_IBOV.json").write_text(
        json.dumps(
            {"cached_at": agora, "index": "IBOV", "tickers": ["PETR4", "VALE3"]}
        ),
        encoding="utf-8",
    )
    (root / "fundos_listados_b3-fii-1_FII.json").write_text(
        json.dumps(
            {
                "cached_at": agora,
                "results": [{"acronym": "ALZR", "id": 870}],
                "total_records": 1,
            }
        ),
        encoding="utf-8",
    )
    (root / "index_history_IBOV_2026.json").write_text(
        json.dumps(
            {
                "cached_at": agora,
                "schema_version": 1,
                "index": "IBOV",
                "year": 2026,
                "values": [["2026-01-02", "125432.10"]],
            }
        ),
        encoding="utf-8",
    )
    (root / "b3_emprestimos_btb-v1_2026-09-22.json").write_text(
        json.dumps({"cached_at": agora, "data": {"PETR4": "194503553"}}),
        encoding="utf-8",
    )
    (root / "codecvm_PETR4.json").write_text(
        json.dumps(
            {
                "cached_at": agora,
                "codeCVM": "9512",
                "nome": "PETROBRAS",
                "cnpj": "33000167000101",
                "isin": "BRPETRACNPR6",
                "encontrado": True,
                "disponivel": True,
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture
def ambiente(tmp_path: Path):
    _seed_legacy(tmp_path)
    paths = DataPaths.for_injected_cache(tmp_path)
    runtime = initialize_persistence(paths, app_version="test")
    repo = MarketRepository(runtime.manager)
    return tmp_path, paths, runtime, repo


class TestMatrizDecimal:
    def test_inventario_corresponde_ao_documento(self):
        inventory = default_market_inventory()
        matriz = {f"{item['table']}.{item['field']}": item for item in inventory.matrix()}
        documento = (_ROOT / "docs" / "misc" / "persistence.md").read_text(
            encoding="utf-8"
        )
        esperados = {
            f"{spec.table}.{spec.field}" for spec in MARKET_DECIMAL_FIELDS
        }
        assert set(matriz) == esperados
        for chave in esperados:
            assert f"`{chave}`" in documento
            entrada = matriz[chave]
            assert entrada["strategy"] in {"integer_scaled", "text_canonical"}
            assert entrada["unit"]
            assert entrada["rounding_policy"] == "none"

    def test_precisao_variavel_e_escala_sem_float(self):
        codec = market_codec()
        texto = codec.encode("provento", "valor_por_unidade", Decimal("0.08355"))
        assert texto == "0.08355"
        assert codec.decode("provento", "valor_por_unidade", texto) == Decimal(
            "0.08355"
        )
        with pytest.raises(PersistenceDecimalError):
            codec.encode("cotacao_diaria", "preco_ultimo", "1.234")
        with pytest.raises(PersistenceDecimalError):
            codec.encode("cotacao_diaria", "preco_ultimo", 1.5)
        with pytest.raises(PersistenceDecimalError):
            codec.encode(
                "cotacao_diaria", "preco_ultimo", "99999999999999999.99"
            )


class TestMigracoesMercado:
    def test_restricoes_de_fk_e_unicidade_ativas(self, runtime):
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                agora = datetime.now(UTC).isoformat()
                conn.execute(
                    "INSERT INTO instrumento (categoria, criado_em, atualizado_em) "
                    "VALUES ('fundo', ?, ?)",
                    (agora, agora),
                )
                instrumento_id = conn.execute(
                    "SELECT id FROM instrumento"
                ).fetchone()[0]
                conn.execute(
                    "INSERT INTO instrumento_alias "
                    "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                    "VALUES (?, 'ticker', 'PETR4', 'B3', ?, ?)",
                    (instrumento_id, agora, agora),
                )
                conn.execute(
                    "INSERT INTO instrumento_alias "
                    "(instrumento_id, tipo, valor, fonte, observado_em, criado_em) "
                    "VALUES (?, 'ticker', 'PETR4', 'B3', ?, ?)",
                    (instrumento_id, agora, agora),
                )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO cotacao_diaria "
                    "(instrumento_id, data_pregao, segmento, preco_minimo, "
                    "preco_maximo, preco_medio, preco_ultimo, qtd_negocios, "
                    "volume_financeiro, qtd_instrumentos, atualizado_em) "
                    "VALUES (9999, '2026-01-01', 'CASH', 1, 1, 1, 1, 1, 1, 1, 'x')"
                )
        with pytest.raises(PersistenceError):
            with runtime.manager.write_transaction() as conn:
                conn.execute(
                    "INSERT INTO provento (instrumento_id, chave_natural, "
                    "hash_conteudo, tipo, valor_por_unidade, "
                    "valor_por_unidade_literal, fonte_principal, prioridade, "
                    "criado_em, atualizado_em) VALUES (9999, 'k', 'h', 'Rendimento', "
                    "'1', '1', 'B3', 1, 'x', 'x')"
                )


class TestRepositorios:
    def test_identidade_ticker_historico_preservado(self, runtime):
        repo = MarketRepository(runtime.manager)
        repo.salvar_identidade_fundo(
            "OLD11",
            id_fnet="123",
            primary_id="1",
            name="FUNDO",
            trading_name="28.737.771/0001-85",
            cnpj="28737771000185",
            type_fund="FII",
            observado_em="2026-01-01T00:00:00+00:00",
        )
        repo.salvar_identidade_fundo(
            "NEW11",
            id_fnet="123",
            primary_id="1",
            name="FUNDO",
            trading_name="28.737.771/0001-85",
            cnpj="28737771000185",
            type_fund="FII",
            observado_em="2026-02-01T00:00:00+00:00",
        )
        aliases = repo.obter_aliases("NEW11")
        tickers = [a for a in aliases if a.tipo == "ticker"]
        assert {a.valor for a in tickers} == {"OLD11", "NEW11"}
        antigo = next(a for a in tickers if a.valor == "OLD11")
        assert antigo.vigente_ate == "2026-02-01T00:00:00+00:00"
        assert repo.resolver_instrumento("ticker", "NEW11") is not None
        assert repo.resolver_instrumento("ticker", "OLD11") is None

    def test_identidade_preserva_tipo_fundo_em_varios_instrumentos(
        self, runtime
    ):
        repo = MarketRepository(runtime.manager)
        for ticker, id_fnet in (("FUND11", "1"), ("FUND12", "2")):
            repo.salvar_identidade_fundo(
                ticker,
                id_fnet=id_fnet,
                name=f"NOME {ticker}",
                trading_name=f"00.000.000/0001-{id_fnet}",
                cnpj=f"000000000001{id_fnet}",
                type_fund="FII",
                observado_em="2026-01-01T00:00:00+00:00",
            )
        primeira = repo.obter_identidade_fundo("FUND11")
        segunda = repo.obter_identidade_fundo("FUND12")
        assert primeira is not None and primeira.type_fund == "FII"
        assert segunda is not None and segunda.type_fund == "FII"
        assert primeira.id_fnet == "1" and segunda.id_fnet == "2"

    def test_cotacao_upsert_idempotente_e_intervalo(self, runtime):
        repo = MarketRepository(runtime.manager)
        trade = _trade()
        arquivo = repo.salvar_arquivo(
            data_pregao=trade.date,
            caminho_relativo="2026-06-25.csv",
            hash_sha256="a" * 64,
        )
        assert repo.salvar_cotacao(trade, arquivo_id=arquivo.id) == "inserted"
        assert repo.salvar_cotacao(trade, arquivo_id=arquivo.id) == "ignored"
        assert repo.salvar_cotacao(
            _trade(last="29.50"), arquivo_id=arquivo.id
        ) == "updated"
        obtidas = repo.obter_cotacoes(date(2026, 6, 25), date(2026, 6, 25))
        assert len(obtidas) == 1
        assert obtidas[0].last_price.value == Decimal("29.50")
        assert repo.datas_disponiveis() == [date(2026, 6, 25)]
        assert repo.obter_proveniencia(date(2026, 6, 25))[0].caminho_relativo == (
            "2026-06-25.csv"
        )
        assert repo.obter_extremos(
            "PETR4", date(2026, 6, 1), date(2026, 6, 30)
        ) == (Decimal("28.50"), Decimal("29.10"))

    def test_proveniencia_divergencia_mesma_data_gera_novo_hash(self, runtime):
        repo = MarketRepository(runtime.manager)
        repo.salvar_arquivo(
            data_pregao=date(2026, 6, 25),
            caminho_relativo="2026-06-25.csv",
            hash_sha256="a" * 64,
        )
        segundo = repo.salvar_arquivo(
            data_pregao=date(2026, 6, 25),
            caminho_relativo="2026-06-25.csv",
            hash_sha256="b" * 64,
        )
        assert segundo.divergencia is True
        assert len(repo.obter_proveniencia(date(2026, 6, 25))) == 2
        with pytest.raises(PersistenceError):
            repo.salvar_arquivo(
                data_pregao=date(2026, 6, 25),
                caminho_relativo="../fora.csv",
                hash_sha256="c" * 64,
            )

    def test_carteira_ultimo_snapshot_e_deduplicacao(self, runtime):
        repo = MarketRepository(runtime.manager)
        primeiro, criado = repo.salvar_snapshot_carteira(
            "IBOV",
            [CarteiraItem("PETR4", 100, Decimal("4.5")), "VALE3"],
            observado_em="2026-01-01T00:00:00+00:00",
        )
        assert criado is True
        repetido, criado2 = repo.salvar_snapshot_carteira(
            "IBOV", ["PETR4", "VALE3"], observado_em="2026-02-01T00:00:00+00:00"
        )
        assert criado2 is True
        mesmo, criado3 = repo.salvar_snapshot_carteira(
            "IBOV", ["VALE3", "PETR4"], observado_em="2026-03-01T00:00:00+00:00"
        )
        assert criado3 is False
        assert mesmo == repetido
        assert primeiro != repetido
        snapshot = repo.obter_snapshot_carteira("IBOV")
        assert snapshot is not None
        assert snapshot.id == mesmo
        assert repo.obter_carteira_corrente("IBOV") == ["PETR4", "VALE3"]
        assert snapshot.data_referencia is None

    def test_listagem_completa_prevalece_sobre_incompleta(self, runtime):
        repo = MarketRepository(runtime.manager)
        completa, criada = repo.salvar_listagem_fundos(
            "FII",
            [{"acronym": "ALZR", "id": 870}],
            completa=True,
            total_records=1,
            observado_em="2026-01-01T00:00:00+00:00",
        )
        assert criada is True
        incompleta, criada2 = repo.salvar_listagem_fundos(
            "FII",
            [{"acronym": "ALZR", "id": 870}],
            completa=False,
            total_records=3,
            observado_em="2026-02-01T00:00:00+00:00",
        )
        assert criada2 is True
        vigente = repo.obter_listagem_vigente("FII")
        assert vigente is not None
        assert vigente.id == completa
        assert vigente.completa is True
        ultimo = repo.obter_ultimo_snapshot_listagem("FII")
        assert ultimo is not None and ultimo.id == incompleta

    def test_fechamentos_ano_corrente_atualiza_anterior_imutavel(self, runtime):
        repo = MarketRepository(runtime.manager)
        ano = date.today().year
        contagem = repo.salvar_fechamentos(
            "IBOV",
            [
                IndexClose(date(ano - 1, 12, 31), Decimal("100.00")),
                IndexClose(date(ano, 1, 2), Decimal("110.00")),
            ],
            ano_atual=ano,
        )
        assert contagem["inserted"] == 2
        repo.salvar_fechamentos(
            "IBOV",
            [
                IndexClose(date(ano - 1, 12, 31), Decimal("999.00")),
                IndexClose(date(ano, 1, 2), Decimal("111.00")),
            ],
            ano_atual=ano,
        )
        serie = repo.obter_fechamentos("IBOV", date(ano - 1, 1, 1), date(ano, 12, 31))
        assert serie[0].close == Decimal("100.00")
        assert serie[1].close == Decimal("111.00")
        assert repo.anos_fechamentos("IBOV") == [ano - 1, ano]

    def test_short_interest_inteiro_e_enriquecimento_aliases(self, runtime):
        repo = MarketRepository(runtime.manager)
        contagem = repo.salvar_saldos(
            date(2026, 9, 22),
            {"PETR4": Decimal("194503553")},
            enriquecimento={
                "PETR4": {
                    "isin": "BRPETRACNPR6",
                    "empresa": "PETROBRAS",
                    "tipo": "PN N2",
                    "mercado": "Neg. Eletrônica D+1",
                }
            },
        )
        assert contagem == {"inserted": 1, "updated": 0, "ignored": 0}
        registro = repo.obter_registro("PETR4", date(2026, 9, 22))
        assert registro is not None
        assert registro.acoes_alugadas == 194503553
        assert registro.isin == "BRPETRACNPR6"
        assert registro.empresa == "PETROBRAS"
        assert repo.resolver_instrumento("isin", "BRPETRACNPR6") is not None
        assert repo.datas_referencia_disponiveis() == [date(2026, 9, 22)]
        with pytest.raises(PersistenceDecimalError):
            repo.salvar_saldos(
                date(2026, 9, 23), {"PETR4": Decimal("1.5")}
            )

    def test_proventos_deduplicacao_prioridade_literal_e_evidencia(self, runtime):
        repo = MarketRepository(runtime.manager)
        base = {
            "tipo": "Rendimento",
            "valor_por_unidade": Decimal("0.08355"),
            "data_base": date(2026, 6, 18),
        }
        assert (
            repo.salvar_provento(
                "ALZR11",
                **base,
                data_pagamento=date(2026, 6, 25),
                fonte="FUNDAMENTUS",
                documento_id="fundamentus_proventos_ALZR11",
            )
            == "inserted"
        )
        assert (
            repo.salvar_provento(
                "ALZR11",
                **base,
                data_pagamento=date(2026, 6, 25),
                fonte="B3",
                documento_id="1224160",
                documento_relativo="fund_doc_html_b3-fii-1_1224160.json",
                url="https://fnet.exemplo?id=1224160",
            )
            == "updated"
        )
        proventos = repo.obter_proventos("ALZR11")
        assert len(proventos) == 1
        provento = proventos[0]
        assert provento.fonte_principal == "B3"
        assert provento.prioridade == 1
        assert provento.valor_por_unidade_literal == "0.08355"
        assert {e.fonte for e in provento.evidencias} == {"FUNDAMENTUS", "B3"}
        assert any(
            e.documento_relativo == "fund_doc_html_b3-fii-1_1224160.json"
            for e in provento.evidencias
        )
        dividendos = repo.obter_dividendos("ALZR11", date(2026, 9, 1))
        assert len(dividendos) == 1
        assert dividendos[0].valor == Decimal("0.08355")
        assert dividendos[0].fonte == "B3"

    def test_codecs_reconstroem_modelos(self, runtime):
        repo = MarketRepository(runtime.manager)
        trade = _trade()
        repo.salvar_cotacao(trade)
        codec = market_codec()
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT c.data_pregao, a.valor, c.segmento, c.preco_minimo, "
                "c.preco_maximo, c.preco_medio, c.preco_ultimo, c.qtd_negocios, "
                "c.volume_financeiro, c.qtd_instrumentos FROM cotacao_diaria c "
                "JOIN instrumento_alias a ON a.instrumento_id = c.instrumento_id "
                "WHERE a.tipo = 'ticker'"
            ).fetchone()
        reconstruido = trade_day_de_linha(linha, codec)
        assert reconstruido.ticker == trade.ticker
        assert reconstruido.last_price == trade.last_price
        repo.salvar_provento(
            "PETR4",
            tipo="Rendimento",
            valor_por_unidade=Decimal("0.5"),
            data_base=date(2026, 1, 2),
            fonte="B3",
        )
        provento = repo.obter_proventos("PETR4")[0]
        linha_dividendo = (
            provento.data_base,
            codec.encode("provento", "valor_por_unidade", provento.valor_por_unidade),
            provento.fonte_principal,
        )
        dividendo = dividendo_consolidado_de_linha(linha_dividendo, codec)
        assert dividendo.valor == Decimal("0.5")
        record = fund_identity_record_de_linha(
            ticker="ALZR11",
            aliases={
                "id_fnet": "20294",
                "id_fnet_principal": "870",
                "nome_exibicao": "ALIANZA",
                "cnpj": "28737771000185",
                "tipo_fundo": "FII",
            },
            updated_at="2026-01-01T00:00:00+00:00",
        )
        assert record is not None
        assert record.ticker == "ALZR11"
        assert fund_identity_record_de_linha(
            ticker="X", aliases={"cnpj": "1"}
        ) is None


class TestImportacaoEValidacao:
    def test_importacao_idempotente_fonte_intacta_e_validacao(self, ambiente):
        root, paths, runtime, repo = ambiente
        antes = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        relatorios = importar_mercado_legado(runtime.manager, paths)
        assert relatorios
        assert all(r.status == "completed" for r in relatorios)
        relatorios2 = importar_mercado_legado(runtime.manager, paths)
        assert sum(r.records_inserted for r in relatorios2) == 0
        assert sum(r.records_updated for r in relatorios2) == 0
        depois = {
            path.relative_to(root): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and "flowscope-data" not in path.parts
        }
        assert depois == antes
        identidade = repo.obter_identidade_fundo("ALZR11")
        assert identidade is not None
        assert identidade.id_fnet == "20294"
        assert repo.resolver_instrumento("isin", "BRPETRACNPR6") is not None
        assert repo.resolver_instrumento("code_cvm", "9512") is not None
        snapshot = repo.obter_snapshot_carteira("IBOV")
        assert snapshot is not None
        assert snapshot.data_referencia is None
        registro = repo.obter_registro("PETR4", date(2026, 9, 22))
        assert registro is not None
        assert registro.isin is None
        assert repo.obter_fechamentos(
            "IBOV", date(2026, 1, 1), date(2026, 12, 31)
        ) == [IndexClose(date(2026, 1, 2), Decimal("125432.10"))]
        relatorio = MarketEquivalenceValidator(repo, paths).validar()
        assert relatorio.passed is True

    def test_validacao_reprova_divergencia_de_cotacao_e_provento(self, ambiente):
        root, paths, runtime, repo = ambiente
        importar_mercado_legado(runtime.manager, paths)
        with runtime.manager.write_transaction() as conn:
            conn.execute(
                "UPDATE cotacao_diaria SET preco_ultimo = preco_ultimo + 1 "
                "WHERE data_pregao = '2026-06-25'"
            )
        relatorio = MarketEquivalenceValidator(repo, paths).validar()
        assert relatorio.passed is False
        assert any(
            check.name == "cotacoes_valores" and not check.passed
            for check in relatorio.checks
        )
        divergente = MarketEquivalenceValidator(
            repo,
            paths,
            proventos_esperados={
                "PETR4": [
                    {
                        "tipo": "Rendimento",
                        "data_base": "2026-01-02",
                        "valor": "0.99",
                    }
                ]
            },
        ).validar()
        assert any(
            check.name == "proventos_representativos" and not check.passed
            for check in divergente.checks
        )

    def test_migracao_bloqueia_sem_equivalencia_e_preserva_legado(
        self, ambiente
    ):
        root, paths, runtime, repo = ambiente
        repo.salvar_cotacao(_trade("EXTRA3", date(2026, 6, 24)))
        servico = MarketMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        relatorio = MigrarMercadoUseCase(servico).executar()
        assert relatorio.sucesso is False
        assert servico.active_source() == "legacy"
        assert relatorio.validacao is not None
        assert relatorio.validacao.passed is False

    def test_cutover_backup_reexecucao_e_rollback(self, ambiente):
        root, paths, runtime, repo = ambiente
        servico = MarketMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        caso = MigrarMercadoUseCase(servico)
        resultado = caso.executar()
        assert resultado.sucesso is True
        assert servico.active_source() == "sqlite"
        assert resultado.backup_path is not None
        backup = Path(resultado.backup_path)
        assert backup.exists()
        repetido = caso.executar()
        assert repetido.sucesso is True
        assert repetido.reexecucao is True
        assert repetido.importacoes == ()
        rollback = caso.executar(rollback=True)
        assert rollback.sucesso is True
        assert servico.active_source() == "sqlite"

    def test_arranque_nao_importa_nem_altera_cutover(self, tmp_path):
        _seed_legacy(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = MarketRepository(runtime.manager)
        assert repo.datas_disponiveis() == []
        servico = MarketMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        assert servico.active_source() == "legacy"


class TestConsumidoresGate:
    def test_repositorio_b3_le_sqlite_sem_cliente(self, runtime):
        repo = MarketRepository(runtime.manager)
        repo.salvar_cotacao(_trade())
        repo.salvar_snapshot_carteira("IBOV", ["PETR4"])
        repo.salvar_fechamentos(
            "IBOV", [IndexClose(date(2026, 1, 2), Decimal("125432.10"))]
        )

        class ClienteProibido:
            def __init__(self) -> None:
                self._cache = CacheManager(cache_dir=Path("/tmp/nao-usado"))
                self.chamadas = 0

            def fetch_file(self, *_args, **_kwargs):
                self.chamadas += 1
                raise AssertionError("não deveria consultar CSV legado")

            def fetch_portfolio(self, *_args, **_kwargs):
                self.chamadas += 1
                raise AssertionError("não deveria consultar portfólio")

            def fetch_index_daily_history(self, *_args, **_kwargs):
                self.chamadas += 1
                raise AssertionError("não deveria consultar histórico")

        cliente = ClienteProibido()
        gate = _Gate()
        consumidor = B3DataRepository(
            client=cliente,
            quotes_port=repo,
            index_port=repo,
            gate=gate,
        )
        assert consumidor.fetch_trades([date(2026, 6, 25)])[0].ticker.value == "PETR4"
        assert consumidor.get_index_tickers("IBOV") == ["PETR4"]
        assert consumidor.get_index_history(
            "IBOV", date(2026, 1, 1), date(2026, 12, 31)
        )[0].close == Decimal("125432.10")
        assert cliente.chamadas == 0

    def test_consumidor_legado_preservado_sem_gate(self, mock_b3_client, sample_csv):
        mock_b3_client.fetch_file.return_value = sample_csv
        consumidor = B3DataRepository(client=mock_b3_client)
        assert len(consumidor.fetch_trades([date(2026, 6, 25)])) == 3

    def test_identidade_sqlite_persistida_e_cache_sem_payload(self, runtime):
        repo = MarketRepository(runtime.manager)
        cache = CacheManager(cache_dir=runtime.paths.cache_dir)
        chamadas = {"n": 0}

        class Cliente:
            def obter_candidato(self, ticker: str):
                del ticker
                chamadas["n"] += 1
                return ResolucaoCandidato(
                    {
                        "id": "20294",
                        "idMain": "870",
                        "fundName": "ALIANZA",
                        "tradingName": "28.737.771/0001-85",
                    },
                    True,
                    "FII",
                )

        fundos = B3FundRepository(
            client=Cliente(),
            identity_port=repo,
            gate=_Gate(),
            cache=cache,
        )
        primeiro = fundos.find_by_ticker("ALZR11")
        segundo = fundos.find_by_ticker("ALZR11")
        assert primeiro == B3Fund(
            ticker="ALZR11",
            fnet_id="20294",
            primary_id="870",
            name="ALIANZA",
            trading_name="28.737.771/0001-85",
        )
        assert segundo is not None
        assert segundo.ticker == "ALZR11"
        assert segundo.fnet_id == "20294"
        assert segundo.name == "ALIANZA"
        assert chamadas["n"] == 1
        meta = cache.read_meta("fund_identity_fresh_b3-fii-1_ALZR11")
        assert meta is not None and set(meta) == {"cached_at", "ticker"}

    def test_short_interest_sqlite_le_e_persiste_enriquecido(self, runtime):
        repo = MarketRepository(runtime.manager)
        chamadas = {"n": 0}
        payload = {
            "table": {
                "pageCount": 1,
                "columns": [
                    {"name": "TckrSymb"},
                    {"name": "Market"},
                    {"name": "StockBalance"},
                    {"name": "ISIN"},
                    {"name": "Company"},
                    {"name": "Type"},
                ],
                "values": [
                    [
                        "PETR4",
                        "Neg. Eletrônica D+1",
                        53184474,
                        "BRPETRACNPR6",
                        "PETROBRAS",
                        "PN N2",
                    ],
                    [
                        "PETR4",
                        "Total",
                        194503553,
                        "BRPETRACNPR6",
                        "PETROBRAS",
                        "PN N2",
                    ],
                ],
            }
        }

        def fetch(_url: str):
            chamadas["n"] += 1
            return payload

        fonte = B3ShortInterestSource(
            cache=CacheManager(cache_dir=runtime.paths.cache_dir),
            fetch=fetch,
            short_interest_port=repo,
            gate=_Gate(),
        )
        valor = fonte.obter_acoes_alugadas("PETR4", date(2026, 9, 22))
        assert valor == Decimal(194503553)
        registro = repo.obter_registro("PETR4", date(2026, 9, 22))
        assert registro is not None
        assert registro.isin == "BRPETRACNPR6"
        assert registro.empresa == "PETROBRAS"
        assert registro.tipo == "PN N2"
        assert registro.mercado == "Neg. Eletrônica D+1"
        assert fonte.obter_acoes_alugadas("PETR4", date(2026, 9, 22)) == valor
        meta = CacheManager(cache_dir=runtime.paths.cache_dir).read_meta(
            "b3_emprestimos_btb-v1_2026-09-22"
        )
        assert meta is not None and "data" not in meta

    def test_fundamentus_persiste_provento_e_le_do_banco(self, runtime):
        repo = MarketRepository(runtime.manager)
        html = (_FIXTURES / "fundamentus" / "proventos_itub4.html").read_text(
            encoding="utf-8"
        )
        chamadas = {"n": 0}

        def loader(_ticker: str) -> str:
            chamadas["n"] += 1
            return html

        provider = FundamentusDividendHistoryProvider(
            loader=loader,
            cache=CacheManager(cache_dir=runtime.paths.cache_dir),
            proventos_port=repo,
            gate=_Gate(),
        )
        dividendos = provider.obter_dividendos("ITUB4", date(2026, 12, 31))
        assert dividendos
        assert chamadas["n"] == 1
        novamente = provider.obter_dividendos("ITUB4", date(2026, 12, 31))
        assert novamente == dividendos
        assert chamadas["n"] == 1
        assert repo.obter_proventos("ITUB4")

    def test_fundamental_repository_reconstroi_proventos_do_banco(self, runtime):
        repo = MarketRepository(runtime.manager)
        repo.salvar_provento(
            "ALZR11",
            tipo="Rendimento",
            valor_por_unidade=Decimal("0.08355"),
            data_base=date(2026, 6, 18),
            data_pagamento=date(2026, 6, 25),
            isento_ir=True,
            codigo_isin="BRALZRCTF006",
            codigo_negociacao="ALZR11",
            fonte="B3",
        )

        class Fundos:
            def obter_nome(self, ticker: str):
                return None

        class Relatorios:
            def extrair_proventos(self, *_args, **_kwargs):
                raise AssertionError("não deveria consultar a B3")

        consumidor = B3FundamentalRepository(
            fund_repository=Fundos(),
            reports_repository=Relatorios(),
            proventos_port=repo,
            gate=_Gate(),
        )
        proventos = consumidor.obter_proventos("ALZR11", date(2026, 9, 1))
        assert len(proventos) == 1
        assert proventos[0].valor_por_unidade.value == Decimal("0.08355")
        assert proventos[0].tipo == "Rendimento"
        assert proventos[0].isento_ir is True

    def test_use_case_fake_de_validacao_reprovada(self):
        class Gateway:
            def active_source(self):
                return "legacy"

            def importar_legado(self):
                return ({"dataset": "x", "status": "completed"},)

            def validar_equivalencia(self):
                return ResultadoValidacao(
                    passed=False,
                    checks=(
                        {
                            "name": "cotacoes_contagem",
                            "passed": False,
                            "details": "legado=2 banco=1",
                        },
                    ),
                )

            def executar_cutover(self):
                raise AssertionError("não deveria executar cutover")

            def executar_rollback(self):
                pass

        relatorio = MigrarMercadoUseCase(Gateway()).executar()
        assert relatorio.sucesso is False
        assert relatorio.estado == "legacy"
        assert relatorio.validacao is not None
        assert relatorio.validacao.falhas


class TestAquisicaoPosCutover:
    def test_b3_client_portfolio_persiste_itens_e_so_frescor(self, runtime):
        import base64

        import responses

        from flowscope.infrastructure.b3.client import B3Client

        repo = MarketRepository(runtime.manager)
        cache = CacheManager(cache_dir=runtime.paths.cache_dir)
        base_url = "https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/GetDownloadPortfolioDay/"
        raw = (
            "IBOV - Carteira do Dia 28/06/26\n"
            "Código;Ação;Tipo;Qtde. Teórica;Part. (%)\n"
            "VALE3;VALE;ON      NM;542.345.678;11,432;\n"
            "PETR4;PETROBRAS;PN      N2;398.765.432;9,876;\n"
        )
        b64 = base64.b64encode(raw.encode("latin-1")).decode()
        cliente = B3Client(
            cache=cache,
            business_day=type("Lookup", (), {"is_business_day": lambda self, d: True})(),
            index_port=repo,
            gate=_Gate(),
        )
        with responses.RequestsMock() as mock:
            mock.get(cliente._build_portfolio_url("IBOV"), body=b64, status=200)
            assert cliente.fetch_portfolio("IBOV") == ["VALE3", "PETR4"]
            snapshot = repo.obter_snapshot_carteira("IBOV")
            assert snapshot is not None
            assert snapshot.itens[0].qtd_teorica == 542345678
            assert snapshot.itens[0].participacao == Decimal("11.432")
            meta = cache.read_meta("portfolio_IBOV")
            assert meta is not None and set(meta) == {"cached_at", "index"}
            assert cliente.fetch_portfolio("IBOV") == ["VALE3", "PETR4"]
            assert len(mock.calls) == 1

    def test_repositorio_adquire_data_ausente_e_persiste(self, runtime):
        repo = MarketRepository(runtime.manager)
        chamadas = {"n": 0}
        csv_content = (
            "RptDt;TckrSymb;SgmtNm;MinPric;MaxPric;TradAvrgPric;LastPric;"
            "TradQty;NtlFinVol;FinInstrmQty\n"
            "2026-06-25;PETR4;CASH;28,50;29,10;28,80;28,90;15000;432000;15000\n"
        )

        class Cliente:
            def __init__(self) -> None:
                self._cache = CacheManager(cache_dir=runtime.paths.cache_dir)

            def fetch_file(self, *_args, **_kwargs):
                chamadas["n"] += 1
                return csv_content

        consumidor = B3DataRepository(
            client=Cliente(),
            quotes_port=repo,
            index_port=repo,
            gate=_Gate(),
        )
        trades = consumidor.fetch_trades([date(2026, 6, 25)])
        assert len(trades) == 1
        assert consumidor.fetch_trades([date(2026, 6, 25)])[0].last_price.value == (
            Decimal("28.90")
        )
        assert chamadas["n"] == 1
        assert repo.datas_disponiveis() == [date(2026, 6, 25)]
        assert repo.obter_proveniencia(date(2026, 6, 25))[0].caminho_relativo == (
            "2026-06-25.csv"
        )

    def test_serie_indice_sqlite_respeita_ttl_e_gravacao_minima(self, runtime):
        repo = MarketRepository(runtime.manager)
        ano = date.today().year
        cache = CacheManager(cache_dir=runtime.paths.cache_dir)
        chamadas = {"n": 0}

        class Cliente:
            def __init__(self) -> None:
                self._cache = cache

            def fetch_index_daily_history(self, _index: str, year: int):
                chamadas["n"] += 1
                return [IndexClose(date(year, 1, 2), Decimal("100.00"))]

        consumidor = B3DataRepository(
            client=Cliente(),
            quotes_port=repo,
            index_port=repo,
            gate=_Gate(),
        )
        assert consumidor.get_index_history(
            "IBOV", date(ano, 1, 1), date(ano, 12, 31)
        )[0].close == Decimal("100.00")
        assert chamadas["n"] == 1
        meta = cache.read_meta(f"index_history_IBOV_{ano}")
        assert meta is not None and "values" not in meta
        assert consumidor.get_index_history(
            "IBOV", date(ano, 1, 1), date(ano, 12, 31)
        )[0].close == Decimal("100.00")
        assert chamadas["n"] == 1
        meta["cached_at"] = (
            datetime.now(UTC) - timedelta(days=2)
        ).isoformat()
        cache.write_meta(f"index_history_IBOV_{ano}", meta)
        consumidor.get_index_history("IBOV", date(ano, 1, 1), date(ano, 12, 31))
        assert chamadas["n"] == 2

    def test_serie_indice_sqlite_preserva_persistido_quando_busca_falha(
        self, runtime
    ):
        repo = MarketRepository(runtime.manager)
        ano = date.today().year
        cache = CacheManager(cache_dir=runtime.paths.cache_dir)
        repo.salvar_fechamentos(
            "IBOV",
            [IndexClose(date(ano, 1, 2), Decimal("100.00"))],
            ano_atual=ano,
        )
        cache.write_meta(
            f"index_history_IBOV_{ano}",
            {
                "cached_at": (
                    datetime.now(UTC) - timedelta(days=2)
                ).isoformat(),
                "schema_version": 1,
                "index": "IBOV",
                "year": ano,
            },
        )
        chamadas = {"n": 0}

        class Cliente:
            def __init__(self) -> None:
                self._cache = cache
                self.serie = []

            def fetch_index_daily_history(self, _index, year):
                chamadas["n"] += 1
                return list(self.serie)

        cliente = Cliente()
        consumidor = B3DataRepository(
            client=cliente,
            quotes_port=repo,
            index_port=repo,
            gate=_Gate(),
        )
        assert consumidor.get_index_history(
            "IBOV", date(ano, 1, 1), date(ano, 1, 3)
        )[0].close == Decimal("100.00")
        assert chamadas["n"] == 1
        cliente.serie = [IndexClose(date(ano, 1, 3), Decimal("101.00"))]
        resultado = consumidor.get_index_history(
            "IBOV", date(ano, 1, 1), date(ano, 1, 4)
        )
        assert [c.close for c in resultado] == [
            Decimal("100.00"), Decimal("101.00")
        ]
        assert chamadas["n"] == 2

    def test_fundos_client_listagem_sqlite_persiste_snapshot(self, runtime):
        from tests.test_infrastructure.test_b3_fund_resilience import (
            _SessaoFake,
            _pagina,
        )

        from flowscope.infrastructure.b3.funds_client import B3FundosClient

        repo = MarketRepository(runtime.manager)
        cache = CacheManager(cache_dir=runtime.paths.cache_dir)
        sessao = _SessaoFake(
            [_pagina([{"acronym": "ALZR", "id": 870}], total=1)]
        )
        client = B3FundosClient(
            cache=cache,
            session=sessao,
            retry_delays=(0, 0, 0),
            index_port=repo,
            gate=_Gate(),
        )
        listagem = client.obter_listagem("FII")
        assert listagem.completa is True
        assert len(sessao.urls) == 1
        snapshot = repo.obter_listagem_vigente("FII")
        assert snapshot is not None
        assert snapshot.itens[0].acronym == "ALZR"
        assert client.obter_listagem("FII").fundos[0]["acronym"] == "ALZR"
        assert len(sessao.urls) == 1
        meta = cache.read_meta("fundos_listados_b3-fii-1_FII")
        assert meta is not None and "results" not in meta


class TestImportacaoFalhaERetomada:
    def test_falha_de_lote_reverte_e_retomada_conclui(self, tmp_path, monkeypatch):
        from flowscope.infrastructure.persistence.errors import PersistenceImportError
        from flowscope.infrastructure.persistence.market_importer_writers import (
            _QuotesCsvWriter,
        )

        _seed_legacy(tmp_path)
        (tmp_path / "2026-06-24.csv").write_text(
            "RptDt;TckrSymb;SgmtNm;MinPric;MaxPric;TradAvrgPric;LastPric;"
            "TradQty;NtlFinVol;FinInstrmQty\n"
            "2026-06-24;PETR4;CASH;28,00;28,80;28,40;28,30;12000;340800;12000\n",
            encoding="utf-8",
        )
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = MarketRepository(runtime.manager)
        original = _QuotesCsvWriter.upsert
        estado = {"n": 0}

        def falha_no_segundo(self, connection, record):
            estado["n"] += 1
            if estado["n"] == 2:
                raise RuntimeError("falha simulada de lote")
            return original(self, connection, record)

        monkeypatch.setattr(_QuotesCsvWriter, "upsert", falha_no_segundo)
        servico = MarketMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo
        )
        relatorio = MigrarMercadoUseCase(servico).executar()
        assert relatorio.sucesso is False
        assert servico.active_source() == "legacy"
        assert repo.datas_disponiveis() == []
        with runtime.manager.connection() as conn:
            linha = conn.execute(
                "SELECT status FROM import_runs WHERE dataset = 'cotacoes_csv' "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        assert linha is not None and linha[0] == "failed"
        monkeypatch.setattr(_QuotesCsvWriter, "upsert", original)
        sucesso = MigrarMercadoUseCase(servico).executar()
        assert sucesso.sucesso is True
        assert servico.active_source() == "sqlite"
        assert sorted(repo.datas_disponiveis()) == [
            date(2026, 6, 24),
            date(2026, 6, 25),
        ]
