"""Importador legado das observações fundamentalistas pelo framework.

Lê ``fundamentos/<TICKER>.json`` somente para leitura, preserva versão de
schema, completude, parser, ``fetched_at``, valores e histórico sem recalcular,
resolve identidade por alias ativo/histórico e cria instrumento mínimo quando
necessário (I1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from flowscope.domain.persistence import (
    DOMINIO_FUNDAMENTOS,
    FONTE_ALIAS_FUNDAMENTOS,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_codecs import (
    registro_de_legado,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    IDENTIDADE_ATIVA,
    IDENTIDADE_CRIADA,
    IDENTIDADE_HISTORICA,
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.fundamental_repository import (
    FundamentalHistoryRepository,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.import_report import (
    ImportacaoComIdentidade,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _ler_json,
    _relativo,
)
from flowscope.infrastructure.persistence.market_importer_sources import (
    _ArquivosLegadoSource,
)
from flowscope.infrastructure.persistence.paths import DataPaths

DATASET = "fundamentos"
_TIPO_DADOS = "observacao_fundamental"


def registros_fundamento(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo legado em registros de observações."""
    chave_relativa = _relativo(paths, path)
    dados, erro = _ler_json(path)
    if erro or dados is None:
        return [
            ImportRecord(
                chave_relativa,
                {"path": chave_relativa},
                errors=(erro or "JSON inválido",),
            )
        ]
    observacoes = dados.get("observacoes")
    if not isinstance(observacoes, Mapping):
        return [
            ImportRecord(
                chave_relativa,
                {"path": chave_relativa},
                errors=("observacoes ausente/inválido",),
            )
        ]
    ticker = path.stem.strip().upper()
    return [
        _registro_observacao(ticker, chave_relativa, str(data_iso), registro)
        for data_iso, registro in sorted(
            observacoes.items(), key=lambda item: str(item[0])
        )
    ]


def _registro_observacao(
    ticker: str,
    chave_relativa: str,
    data_iso: str,
    registro: object,
) -> ImportRecord:
    """Valida uma observação e monta o registro do framework."""
    natural_key = f"{ticker}|{data_iso}"
    if not isinstance(registro, Mapping):
        return ImportRecord(
            natural_key,
            {"path": chave_relativa, "ticker": ticker, "data": data_iso},
            errors=("registro não é objeto",),
        )
    try:
        registro_de_legado(ticker, data_iso, registro)
    except PersistenceValidationError as exc:
        return ImportRecord(
            natural_key,
            {"path": chave_relativa, "ticker": ticker, "data": data_iso},
            errors=(str(exc),),
        )
    payload = {
        "ticker": ticker,
        "data": data_iso,
        "registro": dict(registro),
    }
    return ImportRecord(natural_key, payload)


class _FundamentalWriter:
    """Escritor de observações fundamentalistas na transação do lote."""

    def __init__(
        self: _FundamentalWriter,
        repo: FundamentalHistoryRepository,
    ) -> None:
        """Recebe o repositório de fundamentos."""
        self._repo = repo
        self._identidade = {
            IDENTIDADE_ATIVA: 0,
            IDENTIDADE_HISTORICA: 0,
            IDENTIDADE_CRIADA: 0,
        }
        self._contados: set[str] = set()

    @property
    def identidade(self: _FundamentalWriter) -> dict[str, int]:
        """Retorna as contagens de resolução de identidade da execução."""
        return dict(self._identidade)

    def upsert(
        self: _FundamentalWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava a observação preservando o registro legado."""
        dados = record.payload
        ticker = str(dados["ticker"])
        data_iso = str(dados["data"])
        registro = registro_de_legado(
            ticker, data_iso, dados["registro"]  # type: ignore[arg-type]
        )
        instrumento_id, desfecho = resolver_ou_criar_instrumento(
            connection,
            ticker,
            fonte=FONTE_ALIAS_FUNDAMENTOS,
            observado_em=datetime.now(UTC).isoformat(),
        )
        chave = ticker.strip().upper()
        if chave not in self._contados:
            self._contados.add(chave)
            self._identidade[desfecho] = (
                self._identidade.get(desfecho, 0) + 1
            )
        return self._repo.gravar_registro_em(
            connection, instrumento_id, registro, force=True
        )


class FundamentalLegacyImporter:
    """Orquestra a importação legada de ``fundamentos/*.json``."""

    def __init__(
        self: FundamentalLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: FundamentalHistoryRepository | None = None,
        *,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório e versão da aplicação."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or FundamentalHistoryRepository(manager)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(
        self: FundamentalLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportacaoComIdentidade]:
        """Importa todas as observações legadas e devolve o relatório."""
        files = sorted((self._root / "fundamentos").glob("*.json"))
        if not files:
            return []
        writer = _FundamentalWriter(self._repo)
        source = _ArquivosLegadoSource(
            files, lambda path: registros_fundamento(self._paths, path)
        )
        relatorio = self._framework.execute(
            domain=DOMINIO_FUNDAMENTOS,
            dataset=DATASET,
            source_name="fundamentos/*.json",
            data_type=_TIPO_DADOS,
            source=source,
            writer=writer,
            batch_size=max(batch_size, 1),
        )
        return [ImportacaoComIdentidade(relatorio, writer.identidade)]


def importar_fundamentos_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportacaoComIdentidade]:
    """Atalho funcional para importar fundamentos legados."""
    return FundamentalLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET",
    "FundamentalLegacyImporter",
    "importar_fundamentos_legado",
    "registros_fundamento",
]
