"""Importador legado dos snapshots de direitos e obrigações pelo framework.

Lê ``direitos-obrigacoes/<TICKER>.json`` somente para leitura, preserva
``parser_version``, ``data_referencia``, ``adquirido_em``, assinatura, fontes e
coleções sem recalcular, com identidade I1 e retomada por checkpoint.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from flowscope.domain.persistence import (
    DOMINIO_DIREITOS_OBRIGACOES,
    FONTE_ALIAS_DIREITOS_OBRIGACOES,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    IDENTIDADE_ATIVA,
    IDENTIDADE_CRIADA,
    IDENTIDADE_HISTORICA,
    resolver_ou_criar_instrumento,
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
from flowscope.infrastructure.persistence.renda_fixa_codecs import (
    carteira_legada_de_dict,
)
from flowscope.infrastructure.persistence.renda_fixa_repository import (
    TitulosSQLiteRepository,
)

DATASET = "direitos_obrigacoes"
_TIPO_DADOS = "snapshot_direitos_obrigacoes"


def registro_direitos(
    paths: DataPaths, path: Path
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo legado em um registro de snapshot."""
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
    ticker = path.stem.strip().upper()
    natural_key = ticker or chave_relativa
    try:
        carteira = carteira_legada_de_dict(dados)
    except (
        PersistenceValidationError,
        TypeError,
        ValueError,
        KeyError,
        ArithmeticError,
    ) as exc:
        return [
            ImportRecord(
                natural_key,
                {"path": chave_relativa, "ticker": ticker},
                errors=(f"carteira inválida: {exc}",),
            )
        ]
    ticker_final = carteira.ticker or ticker
    payload = {
        "ticker": ticker_final,
        "dados": dict(dados),
    }
    return [ImportRecord(natural_key, payload)]


class _RightsWriter:
    """Escritor de snapshots de direitos na transação do lote."""

    def __init__(
        self: _RightsWriter, repo: TitulosSQLiteRepository
    ) -> None:
        """Recebe o repositório SQLite de direitos."""
        self._repo = repo
        self._identidade = {
            IDENTIDADE_ATIVA: 0,
            IDENTIDADE_HISTORICA: 0,
            IDENTIDADE_CRIADA: 0,
        }
        self._contados: set[str] = set()

    @property
    def identidade(self: _RightsWriter) -> dict[str, int]:
        """Retorna as contagens de resolução de identidade da execução."""
        return dict(self._identidade)

    def upsert(
        self: _RightsWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava o snapshot preservando a carteira legada."""
        dados = record.payload
        carteira = carteira_legada_de_dict(
            dados["dados"]  # type: ignore[arg-type]
        )
        ticker = carteira.ticker or str(dados.get("ticker") or "")
        instrumento_id, desfecho = resolver_ou_criar_instrumento(
            connection,
            ticker,
            fonte=FONTE_ALIAS_DIREITOS_OBRIGACOES,
            observado_em=datetime.now(UTC).isoformat(),
        )
        chave = ticker.strip().upper()
        if chave not in self._contados:
            self._contados.add(chave)
            self._identidade[desfecho] = (
                self._identidade.get(desfecho, 0) + 1
            )
        return self._repo.gravar_snapshot_em(
            connection, instrumento_id, carteira
        )


class DireitosLegacyImporter:
    """Orquestra a importação legada de ``direitos-obrigacoes/*.json``."""

    def __init__(
        self: DireitosLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: TitulosSQLiteRepository | None = None,
        *,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório e versão da aplicação."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or TitulosSQLiteRepository(manager)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(
        self: DireitosLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportacaoComIdentidade]:
        """Importa todos os snapshots legados e devolve o relatório."""
        files = sorted((self._root / "direitos-obrigacoes").glob("*.json"))
        if not files:
            return []
        writer = _RightsWriter(self._repo)
        source = _ArquivosLegadoSource(
            files, lambda path: registro_direitos(self._paths, path)
        )
        relatorio = self._framework.execute(
            domain=DOMINIO_DIREITOS_OBRIGACOES,
            dataset=DATASET,
            source_name="direitos-obrigacoes/*.json",
            data_type=_TIPO_DADOS,
            source=source,
            writer=writer,
            batch_size=max(batch_size, 1),
        )
        return [ImportacaoComIdentidade(relatorio, writer.identidade)]


def importar_direitos_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportacaoComIdentidade]:
    """Atalho funcional para importar direitos e obrigações legados."""
    return DireitosLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET",
    "DireitosLegacyImporter",
    "importar_direitos_legado",
    "registro_direitos",
]
