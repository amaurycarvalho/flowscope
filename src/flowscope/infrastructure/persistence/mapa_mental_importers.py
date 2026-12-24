"""Importadores legados do mapa mental e das avaliações qualitativas.

Lê ``mind-maps/*.json`` e ``fundamental-qualitative/*.json`` somente para
leitura pelo framework existente, preservando payloads, versões e proveniência
sem recalcular, com chave natural/hash, checkpoint, retomada e identidade I1.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from flowscope.domain.persistence import (
    DOMINIO_AVALIACOES_QUALITATIVAS,
    DOMINIO_MAPA_MENTAL,
    FONTE_ALIAS_AVALIACAO_QUALITATIVA,
    FONTE_ALIAS_MAPA_MENTAL,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError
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
from flowscope.infrastructure.persistence.mapa_mental_codecs import (
    MindMapCodec,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    MindMapRepository,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _relativo,
)
from flowscope.infrastructure.persistence.market_importer_sources import (
    _ArquivosLegadoSource,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.qualitativas_codecs import (
    QualitativeCodec,
)
from flowscope.infrastructure.persistence.qualitativas_repository import (
    QualitativeEvaluationRepository,
)

DATASET_MAPAS = "mapas_mentais"
DATASET_QUALITATIVAS = "avaliacoes_qualitativas"
_TIPO_DADOS_MAPA = "mapa_mental"
_TIPO_DADOS_QUALITATIVA = "avaliacao_qualitativa"
_DIRETORIO_MAPAS = "mind-maps"
_DIRETORIO_QUALITATIVAS = "fundamental-qualitative"


def registros_mapa(
    paths: DataPaths,
    path: Path,
    *,
    codec: MindMapCodec | None = None,
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo ``mind-maps/<TICKER>.json`` em um registro."""
    chave_relativa = _relativo(paths, path)
    ticker = path.stem.strip().upper()
    base = {"path": chave_relativa, "ticker": ticker}
    try:
        texto = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [
            ImportRecord(ticker, base, errors=(f"arquivo ilegível: {exc}",))
        ]
    codec_efetivo = codec or MindMapCodec()
    mapa = codec_efetivo.decodificar(texto, ticker=ticker)
    if mapa is None:
        return [
            ImportRecord(
                ticker,
                base,
                errors=("JSON inválido ou schema desconhecido",),
            )
        ]
    payload = {"ticker": ticker, "mapa": mapa}
    return [
        ImportRecord(
            ticker,
            payload,
            content_hash=codec_efetivo.hash_conteudo(mapa),
        )
    ]


def registros_qualitativas(
    paths: DataPaths,
    path: Path,
    *,
    codec: QualitativeCodec | None = None,
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo ``fundamental-qualitative/<TICKER>.json``."""
    chave_relativa = _relativo(paths, path)
    ticker = path.stem.strip().upper()
    base_arquivo = {
        "path": chave_relativa,
        "ticker": ticker,
        "criterio": "<arquivo>",
    }
    try:
        texto = path.read_text(encoding="utf-8")
        dados = json.loads(texto, parse_float=Decimal)
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        return [
            ImportRecord(
                f"{ticker}|<arquivo>",
                base_arquivo,
                errors=(f"JSON inválido: {exc}",),
            )
        ]
    if not isinstance(dados, dict) or not isinstance(
        dados.get("avaliacoes"), dict
    ):
        return [
            ImportRecord(
                f"{ticker}|<arquivo>",
                base_arquivo,
                errors=("bloco avaliacoes ausente/inválido",),
            )
        ]
    codec_efetivo = codec or QualitativeCodec()
    registros: list[ImportRecord] = []
    for criterio, item in sorted(
        dados["avaliacoes"].items(), key=lambda par: str(par[0])
    ):
        registros.append(
            _registro_qualitativa(
                chave_relativa,
                ticker,
                str(criterio),
                item,
                codec_efetivo,
            )
        )
    return registros


def _registro_qualitativa(
    chave_relativa: str,
    ticker: str,
    criterio: str,
    item: object,
    codec: QualitativeCodec,
) -> ImportRecord:
    """Valida uma avaliação qualitativa legada e monta o registro."""
    natural_key = f"{ticker}|{criterio}"
    base = {
        "path": chave_relativa,
        "ticker": ticker,
        "criterio": criterio,
    }
    try:
        avaliacao = codec.decodificar_legado(item, criterio=criterio)
    except (PersistenceError, ValueError, TypeError, KeyError) as exc:
        return ImportRecord(natural_key, base, errors=(str(exc),))
    payload = {
        "ticker": ticker,
        "criterio": criterio,
        "avaliacao": avaliacao,
    }
    return ImportRecord(
        natural_key,
        payload,
        content_hash=codec.hash_conteudo(avaliacao),
    )


class _MapaWriter:
    """Escritor do mapa mental na transação do lote de importação."""

    def __init__(self: _MapaWriter, repo: MindMapRepository) -> None:
        """Recebe o repositório do mapa mental."""
        self._repo = repo
        self._identidade = _contadores_identidade()
        self._contados: set[str] = set()

    @property
    def identidade(self: _MapaWriter) -> dict[str, int]:
        """Retorna as contagens de resolução de identidade da execução."""
        return dict(self._identidade)

    def upsert(self: _MapaWriter, connection: object, record: ImportRecord) -> str:
        """Grava o mapa preservando o payload legado sem recalcular."""
        dados = record.payload
        ticker = str(dados["ticker"])
        mapa = dados["mapa"]
        instrumento_id, desfecho = resolver_ou_criar_instrumento(
            connection,
            ticker,
            fonte=FONTE_ALIAS_MAPA_MENTAL,
            observado_em=datetime.now(UTC).isoformat(),
        )
        _contar_identidade(self._identidade, self._contados, ticker, desfecho)
        return self._repo.gravar_em(
            connection,  # type: ignore[arg-type]
            mapa,  # type: ignore[arg-type]
            instrumento_id=instrumento_id,
        )


class _QualitativaWriter:
    """Escritor qualitativo na transação do lote de importação."""

    def __init__(
        self: _QualitativaWriter, repo: QualitativeEvaluationRepository
    ) -> None:
        """Recebe o repositório das avaliações qualitativas."""
        self._repo = repo
        self._identidade = _contadores_identidade()
        self._contados: set[str] = set()

    @property
    def identidade(self: _QualitativaWriter) -> dict[str, int]:
        """Retorna as contagens de resolução de identidade da execução."""
        return dict(self._identidade)

    def upsert(
        self: _QualitativaWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava a avaliação preservando datas e decimais exatos."""
        dados = record.payload
        ticker = str(dados["ticker"])
        criterio = str(dados["criterio"])
        avaliacao = dados["avaliacao"]
        instrumento_id, desfecho = resolver_ou_criar_instrumento(
            connection,
            ticker,
            fonte=FONTE_ALIAS_AVALIACAO_QUALITATIVA,
            observado_em=datetime.now(UTC).isoformat(),
        )
        _contar_identidade(self._identidade, self._contados, ticker, desfecho)
        return self._repo.gravar_em(
            connection,  # type: ignore[arg-type]
            ticker,
            criterio,
            avaliacao,  # type: ignore[arg-type]
            instrumento_id=instrumento_id,
        )


class MindMapLegacyImporter:
    """Orquestra a importação legada de ``mind-maps/*.json``."""

    def __init__(
        self: MindMapLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: MindMapRepository | None = None,
        *,
        codec: MindMapCodec | None = None,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório, codec e versão."""
        self._paths = paths
        self._codec = codec or MindMapCodec()
        self._repo = repo or MindMapRepository(manager, codec=self._codec)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(
        self: MindMapLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportacaoComIdentidade]:
        """Importa os arquivos legados presentes e devolve o relatório."""
        files = sorted((self._root / _DIRETORIO_MAPAS).glob("*.json"))
        if not files:
            return []
        writer = _MapaWriter(self._repo)
        source = _ArquivosLegadoSource(
            files,
            lambda path: registros_mapa(
                self._paths, path, codec=self._codec
            ),
        )
        relatorio = self._framework.execute(
            domain=DOMINIO_MAPA_MENTAL,
            dataset=DATASET_MAPAS,
            source_name="mind-maps/*.json",
            data_type=_TIPO_DADOS_MAPA,
            source=source,
            writer=writer,
            batch_size=max(batch_size, 1),
        )
        return [ImportacaoComIdentidade(relatorio, writer.identidade)]


class QualitativeLegacyImporter:
    """Orquestra a importação legada das avaliações qualitativas."""

    def __init__(
        self: QualitativeLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: QualitativeEvaluationRepository | None = None,
        *,
        codec: QualitativeCodec | None = None,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório, codec e versão."""
        self._paths = paths
        self._codec = codec or QualitativeCodec()
        self._repo = repo or QualitativeEvaluationRepository(
            manager, codec=self._codec
        )
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(
        self: QualitativeLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportacaoComIdentidade]:
        """Importa os arquivos legados presentes e devolve o relatório."""
        files = sorted(
            (self._root / _DIRETORIO_QUALITATIVAS).glob("*.json")
        )
        if not files:
            return []
        writer = _QualitativaWriter(self._repo)
        source = _ArquivosLegadoSource(
            files,
            lambda path: registros_qualitativas(
                self._paths, path, codec=self._codec
            ),
        )
        relatorio = self._framework.execute(
            domain=DOMINIO_AVALIACOES_QUALITATIVAS,
            dataset=DATASET_QUALITATIVAS,
            source_name="fundamental-qualitative/*.json",
            data_type=_TIPO_DADOS_QUALITATIVA,
            source=source,
            writer=writer,
            batch_size=max(batch_size, 1),
        )
        return [ImportacaoComIdentidade(relatorio, writer.identidade)]


def importar_mapas_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportacaoComIdentidade]:
    """Atalho funcional para importar os mapas mentais legados."""
    return MindMapLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


def importar_qualitativas_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportacaoComIdentidade]:
    """Atalho funcional para importar as avaliações qualitativas legadas."""
    return QualitativeLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


def _contadores_identidade() -> dict[str, int]:
    """Cria o dicionário de contagens de identidade I1 zerado."""
    return {
        IDENTIDADE_ATIVA: 0,
        IDENTIDADE_HISTORICA: 0,
        IDENTIDADE_CRIADA: 0,
    }


def _contar_identidade(
    contadores: dict[str, int],
    contados: set[str],
    ticker: str,
    desfecho: str,
) -> None:
    """Contabiliza o desfecho de identidade uma vez por ticker."""
    chave = ticker.strip().upper()
    if chave in contados:
        return
    contados.add(chave)
    contadores[desfecho] = contadores.get(desfecho, 0) + 1


__all__ = [
    "DATASET_MAPAS",
    "DATASET_QUALITATIVAS",
    "MindMapLegacyImporter",
    "QualitativeLegacyImporter",
    "importar_mapas_legado",
    "importar_qualitativas_legado",
    "registros_mapa",
    "registros_qualitativas",
]
