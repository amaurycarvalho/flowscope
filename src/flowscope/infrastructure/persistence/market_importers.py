"""Importadores legados do domínio de mercado pelo framework de importação.

A fonte é somente leitura e os arquivos legados nunca são movidos ou
alterados. Cada arquivo/dataset é importado com chave natural/hash, em lotes
transacionais, permitindo retomada pelo checkpoint do framework.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.import_control import ImportRunReport
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
    ImportRecord,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _DATA_NO_NOME,
    _EMPRESTIMO_NO_NOME,
    _itens_listagem_legado,
    _tipo_listagem,
)
from flowscope.infrastructure.persistence.market_importer_sources import (
    _ArquivosLegadoSource,
    registro_carteira,
    registro_csv,
    registro_historico,
    registro_identidade,
    registro_listagem,
    registro_short_interest,
    registros_classes,
    registros_codecvm,
    registros_resolucao,
)
from flowscope.infrastructure.persistence.market_importer_writers import (
    _FundIdentityWriter,
    _IdentityAliasesWriter,
    _IndexHistoryWriter,
    _ListingWriter,
    _PortfolioWriter,
    _QuotesCsvWriter,
    _ShortInterestWriter,
)
from flowscope.infrastructure.persistence.market_repositories import MarketRepository
from flowscope.infrastructure.persistence.paths import DataPaths

DOMINIO = "mercado"


class MarketLegacyImporter:
    """Orquestra a importação de todos os stores legados de mercado."""

    def __init__(
        self: MarketLegacyImporter,
        manager: DatabaseManager,
        paths: DataPaths,
        repo: MarketRepository | None = None,
        *,
        app_version: str = "unknown",
    ) -> None:
        """Recebe gerenciador, caminhos, repositório e versão da aplicação."""
        self._manager = manager
        self._paths = paths
        self._repo = repo or MarketRepository(manager)
        self._framework = ImportFramework(manager, app_version=app_version)
        self._root = Path(paths.legacy_root)

    def importar(self: MarketLegacyImporter, *, batch_size: int = 100) -> list[ImportRunReport]:
        """Importa todos os datasets legados e devolve os relatórios."""
        relatorios: list[ImportRunReport] = []
        relatorios.extend(self._importar_identidades(batch_size))
        relatorios.extend(self._importar_aliases(batch_size))
        relatorios.extend(self._importar_carteiras(batch_size))
        relatorios.extend(self._importar_listagens(batch_size))
        relatorios.extend(self._importar_historicos(batch_size))
        relatorios.extend(self._importar_short_interest(batch_size))
        relatorios.extend(self._importar_csvs(batch_size))
        return relatorios

    def _executar(
        self: MarketLegacyImporter,
        dataset: str,
        source_name: str,
        data_type: str,
        files: Sequence[Path],
        parser: Callable[[Path], Sequence[ImportRecord]],
        writer: object,
        *,
        batch_size: int,
    ) -> ImportRunReport | None:
        """Executa uma importação quando há arquivos da fonte."""
        if not files:
            return None
        return self._framework.execute(
            domain=DOMINIO,
            dataset=dataset,
            source_name=source_name,
            data_type=data_type,
            source=_ArquivosLegadoSource(files, parser),
            writer=writer,
            batch_size=max(batch_size, 1),
        )

    def _executar_dataset(
        self: MarketLegacyImporter,
        dataset: str,
        source_name: str,
        data_type: str,
        files: Sequence[Path],
        parser: Callable[[DataPaths, Path], Sequence[ImportRecord]],
        writer: object,
        batch_size: int,
    ) -> list[ImportRunReport]:
        """Adapta o parser de arquivo com os caminhos lógicos."""
        relatorio = self._executar(
            dataset,
            source_name,
            data_type,
            files,
            lambda path: parser(self._paths, path),
            writer,
            batch_size=batch_size,
        )
        return [relatorio] if relatorio else []

    def _importar_identidades(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa ``fund_identity/*.json``."""
        return self._executar_dataset(
            "fund_identity", "fund_identity/*.json", "identidade_fundo",
            sorted((self._root / "fund_identity").glob("*.json")),
            registro_identidade, _FundIdentityWriter(self._repo, self._paths), batch_size,
        )

    def _importar_aliases(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa caches de resolução, classes de fundo e codeCVM."""
        relatorios: list[ImportRunReport] = []
        for dataset, padrao, parser in (
            ("fund_resolution", "fund_resolution_*.json", registros_resolucao),
            ("fund_classes", "fund_classes_*.json", registros_classes),
            ("codecvm", "codecvm_*.json", registros_codecvm),
        ):
            files = sorted(self._root.glob(padrao))
            relatorios.extend(self._executar_dataset(
                dataset, padrao, "identidade_aliases", files,
                parser, _IdentityAliasesWriter(self._repo, self._paths), batch_size,
            ))
        return relatorios

    def _importar_carteiras(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa ``portfolio_<ÍNDICE>.json``."""
        return self._executar_dataset(
            "portfolio", "portfolio_*.json", "carteira_indice",
            sorted(self._root.glob("portfolio_*.json")),
            registro_carteira, _PortfolioWriter(self._repo, self._paths), batch_size,
        )

    def _importar_listagens(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa ``fundos_listados_*.json``."""
        return self._executar_dataset(
            "fundos_listados", "fundos_listados_*.json", "listagem_fundos",
            sorted(self._root.glob("fundos_listados_*.json")),
            registro_listagem, _ListingWriter(self._repo, self._paths), batch_size,
        )

    def _importar_historicos(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa ``index_history_<ÍNDICE>_<ANO>.json``."""
        return self._executar_dataset(
            "index_history", "index_history_*.json", "serie_indice",
            sorted(self._root.glob("index_history_*.json")),
            registro_historico, _IndexHistoryWriter(self._repo, self._paths), batch_size,
        )

    def _importar_short_interest(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa ``b3_emprestimos_<versão>_<DATA>.json`` versionados."""
        files = sorted(
            path
            for path in self._root.glob("b3_emprestimos_*.json")
            if _EMPRESTIMO_NO_NOME.match(path.name)
        )
        return self._executar_dataset(
            "short_interest", "b3_emprestimos_*.json", "short_interest",
            files,
            registro_short_interest, _ShortInterestWriter(self._repo, self._paths), batch_size,
        )

    def _importar_csvs(self: MarketLegacyImporter, batch_size: int) -> list[ImportRunReport]:
        """Importa os CSVs diários consolidados da B3."""
        files = [path for path in sorted(self._root.glob("*.csv")) if _DATA_NO_NOME.match(path.name)]
        return self._executar_dataset(
            "cotacoes_csv", "AAAA-MM-DD.csv", "cotacao_diaria", files,
            registro_csv, _QuotesCsvWriter(self._repo, self._paths), min(batch_size, 10),
        )


def importar_mercado_legado(
    manager: DatabaseManager,
    paths: DataPaths,
    *,
    batch_size: int = 100,
    app_version: str = "unknown",
) -> list[ImportRunReport]:
    """Atalho funcional para executar todos os importadores legados."""
    return MarketLegacyImporter(manager, paths, app_version=app_version).importar(batch_size=batch_size)


__all__ = [
    "DOMINIO",
    "_DATA_NO_NOME",
    "MarketLegacyImporter",
    "_itens_listagem_legado",
    "_tipo_listagem",
    "importar_mercado_legado",
]
