"""Importadores legados dos históricos JSONL dos motores analíticos.

Lê ``fundamental-ratings/*.jsonl`` e ``fundamental-ratings-simple/*.jsonl``
somente para leitura, preservando versões, perfis, fingerprints, execuções e
payload de cada linha, sem recalcular. Usa o framework de importação com lotes,
checkpoint, retomada, identidade I1 e fonte intacta.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from flowscope.application.analytics_ports import (
    ORIGEM_IMPORTADO,
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
)
from flowscope.domain.persistence import (
    DOMINIO_MOTORES_ANALITICOS,
    FONTE_ALIAS_MOTORES_ANALITICOS,
)
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError
from flowscope.infrastructure.persistence.fundamental_identity import (
    IDENTIDADE_ATIVA,
    IDENTIDADE_CRIADA,
    IDENTIDADE_HISTORICA,
    resolver_ou_criar_instrumento,
)
from flowscope.infrastructure.persistence.import_control import ImportRunReport
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.market_importer_common import _relativo
from flowscope.infrastructure.persistence.market_importer_sources import (
    _ArquivosLegadoSource,
)
from flowscope.infrastructure.persistence.paths import DataPaths

DATASET_COMPLETO = "fundamental_ratings"
DATASET_SIMPLIFICADO = "fundamental_ratings_simple"
_TIPO_DADOS = "resultado_analitico"


class ImportacaoMotoresAnaliticos:
    """Relatório de importação com identidade I1 e linhas sem fingerprint."""

    def __init__(
        self: ImportacaoMotoresAnaliticos,
        run: ImportRunReport,
        identidade: dict[str, int],
        linhas_sem_fingerprint: int,
    ) -> None:
        """Guarda o relatório-base, contagens de identidade e ausências."""
        self.run = run
        self.identidade = identidade
        self.linhas_sem_fingerprint = linhas_sem_fingerprint

    def __getattr__(self: ImportacaoMotoresAnaliticos, nome: str) -> object:
        """Encaminha atributos do relatório-base do framework."""
        return getattr(self.run, nome)

    def as_dict(self: ImportacaoMotoresAnaliticos) -> dict[str, object]:
        """Serializa o relatório com identidade e linhas sem fingerprint."""
        dados = self.run.as_dict()
        dados["identidade"] = dict(self.identidade)
        dados["linhas_sem_fingerprint"] = self.linhas_sem_fingerprint
        return dados


def registros_motores_analiticos(
    paths: DataPaths,
    path: Path,
    tipo_analise: str,
    *,
    codec: AnalyticsCodec | None = None,
) -> Sequence[ImportRecord]:
    """Interpreta um arquivo JSONL legado em registros de execução."""
    chave_relativa = _relativo(paths, path)
    try:
        linhas = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [
            ImportRecord(
                chave_relativa,
                {"path": chave_relativa},
                errors=(f"arquivo ilegível: {exc}",),
            )
        ]
    ticker = path.stem.strip().upper()
    codec_efetivo = codec or AnalyticsCodec()
    return [
        _registro_linha(
            ticker,
            tipo_analise,
            chave_relativa,
            indice,
            linha,
            codec_efetivo,
        )
        for indice, linha in enumerate(linhas, start=1)
        if linha.strip()
    ]


def _registro_linha(
    ticker: str,
    tipo_analise: str,
    chave_relativa: str,
    indice: int,
    linha: str,
    codec: AnalyticsCodec,
) -> ImportRecord:
    """Valida uma linha JSONL e monta o registro do framework."""
    natural_key = f"{ticker}|{indice}"
    base = {
        "path": chave_relativa,
        "ticker": ticker,
        "tipo_analise": tipo_analise,
        "linha": indice,
    }
    try:
        dados = json.loads(linha)
    except json.JSONDecodeError as exc:
        return ImportRecord(
            natural_key, base, errors=(f"JSON inválido: {exc}",)
        )
    if not isinstance(dados, Mapping):
        return ImportRecord(
            natural_key, base, errors=("linha JSONL não é objeto",)
        )
    try:
        resultado = codec.decodificar_payload(tipo_analise, linha)
        codec.validar_resultado(resultado)
    except (PersistenceError, ValueError, TypeError, KeyError) as exc:
        return ImportRecord(
            natural_key, base, errors=(f"resultado inválido: {exc}",)
        )
    payload = {**base, "raw": linha}
    return ImportRecord(natural_key, payload)


class _AnalyticsWriter:
    """Escritor de resultados analíticos na transação do lote."""

    def __init__(
        self: _AnalyticsWriter,
        repo: AnalyticsRepository,
        codec: AnalyticsCodec,
    ) -> None:
        """Recebe o repositório e o codec analítico."""
        self._repo = repo
        self._codec = codec
        self._identidade = {
            IDENTIDADE_ATIVA: 0,
            IDENTIDADE_HISTORICA: 0,
            IDENTIDADE_CRIADA: 0,
        }
        self._contados: set[str] = set()
        self._sem_fingerprint = 0

    @property
    def identidade(self: _AnalyticsWriter) -> dict[str, int]:
        """Retorna as contagens de resolução de identidade da execução."""
        return dict(self._identidade)

    @property
    def linhas_sem_fingerprint(self: _AnalyticsWriter) -> int:
        """Retorna a contagem de linhas importadas sem fingerprint."""
        return self._sem_fingerprint

    def upsert(
        self: _AnalyticsWriter, connection: object, record: ImportRecord
    ) -> str:
        """Grava o resultado preservando o payload legado sem recalcular."""
        dados = record.payload
        tipo = str(dados["tipo_analise"])
        ticker = str(dados["ticker"])
        raw = str(dados["raw"])
        registro = self._codec.serializar_para_tipo(tipo, raw)
        registro = replace(
            registro,
            ticker=ticker.strip().upper(),
            origem=ORIGEM_IMPORTADO,
        )
        instrumento_id, desfecho = resolver_ou_criar_instrumento(
            connection,  # type: ignore[arg-type]
            ticker,
            fonte=FONTE_ALIAS_MOTORES_ANALITICOS,
            observado_em=datetime.now(UTC).isoformat(),
        )
        chave = ticker.strip().upper()
        if chave not in self._contados:
            self._contados.add(chave)
            self._identidade[desfecho] = (
                self._identidade.get(desfecho, 0) + 1
            )
        if registro.fingerprint_entradas is None:
            self._sem_fingerprint += 1
        self._repo.anexar_registro_em(
            connection,  # type: ignore[arg-type]
            registro,
            instrumento_id=instrumento_id,
        )
        return "inserted"


class AnalyticsLegacyImporter:
    """Orquestra a importação legada dos dois históricos JSONL."""

    def __init__(
        self: AnalyticsLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: AnalyticsRepository | None = None,
        *,
        codec: AnalyticsCodec | None = None,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório, codec e versão."""
        self._manager = manager
        self._paths = paths
        self._codec = codec or AnalyticsCodec()
        self._repo = repo or AnalyticsRepository(manager, codec=self._codec)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(
        self: AnalyticsLegacyImporter, *, batch_size: int = 100
    ) -> list[ImportacaoMotoresAnaliticos]:
        """Importa os datasets legados presentes e devolve os relatórios."""
        relatorios: list[ImportacaoMotoresAnaliticos] = []
        for diretorio, tipo, dataset, source_name in (
            (
                "fundamental-ratings",
                TIPO_GRAHAM_BUFFETT,
                DATASET_COMPLETO,
                "fundamental-ratings/*.jsonl",
            ),
            (
                "fundamental-ratings-simple",
                TIPO_GB_SIMPLE,
                DATASET_SIMPLIFICADO,
                "fundamental-ratings-simple/*.jsonl",
            ),
        ):
            relatorio = self._importar_dataset(
                diretorio,
                tipo,
                dataset,
                source_name,
                batch_size=batch_size,
            )
            if relatorio is not None:
                relatorios.append(relatorio)
        return relatorios

    def _importar_dataset(
        self: AnalyticsLegacyImporter,
        diretorio: str,
        tipo_analise: str,
        dataset: str,
        source_name: str,
        *,
        batch_size: int,
    ) -> ImportacaoMotoresAnaliticos | None:
        """Importa um diretório JSONL, se houver arquivos."""
        files = sorted((self._root / diretorio).glob("*.jsonl"))
        if not files:
            return None
        writer = _AnalyticsWriter(self._repo, self._codec)
        source = _ArquivosLegadoSource(
            files,
            lambda path: registros_motores_analiticos(
                self._paths, path, tipo_analise, codec=self._codec
            ),
        )
        relatorio = self._framework.execute(
            domain=DOMINIO_MOTORES_ANALITICOS,
            dataset=dataset,
            source_name=source_name,
            data_type=_TIPO_DADOS,
            source=source,
            writer=writer,
            batch_size=max(batch_size, 1),
        )
        return ImportacaoMotoresAnaliticos(
            relatorio,
            writer.identidade,
            writer.linhas_sem_fingerprint,
        )


def importar_motores_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportacaoMotoresAnaliticos]:
    """Atalho funcional para importar os históricos JSONL legados."""
    return AnalyticsLegacyImporter(
        manager, paths, app_version=app_version
    ).importar(batch_size=batch_size)


__all__ = [
    "DATASET_COMPLETO",
    "DATASET_SIMPLIFICADO",
    "AnalyticsLegacyImporter",
    "ImportacaoMotoresAnaliticos",
    "importar_motores_legado",
    "registros_motores_analiticos",
]
