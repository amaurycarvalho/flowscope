"""Resolução centralizada dos caminhos da persistência local.

O banco SQLite fica em um diretório de dados persistente próprio da aplicação,
separado de código, instalação, cache, configuração e arquivos originais. Os
arquivos legados continuam no diretório de cache atual e são referenciados por
caminho relativo à raiz lógica do acervo.
"""

from __future__ import annotations

import os
import platform
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from flowscope.infrastructure.persistence.errors import PersistenceValidationError

#: Nome do arquivo principal do banco SQLite.
NOME_ARQUIVO_BANCO = "flowscope.db"

#: Nome do diretório de backups dentro do diretório de dados.
NOME_DIRETORIO_BACKUPS = "backups"

#: Nome do arquivo de configuração dentro do diretório de configuração.
NOME_ARQUIVO_CONFIG = "config.json"

#: Nome do diretório de logs dentro do diretório de configuração.
NOME_DIRETORIO_LOGS = "logs"


@dataclass(frozen=True)
class DataPaths:
    """Caminhos resolvidos da persistência e do acervo legado."""

    data_dir: Path
    cache_dir: Path
    config_dir: Path
    logs_dir: Path
    backups_dir: Path
    legacy_root: Path

    @property
    def db_path(self: DataPaths) -> Path:
        """Caminho do banco SQLite principal."""
        return self.data_dir / NOME_ARQUIVO_BANCO

    @property
    def config_path(self: DataPaths) -> Path:
        """Caminho do ``config.json`` operacional, mantido fora do banco."""
        return self.config_dir / NOME_ARQUIVO_CONFIG

    def legacy_relative_path(self: DataPaths, path: Path | str) -> str:
        """Retorna a referência relativa à raiz lógica para um caminho do acervo."""
        raiz = self.legacy_root.resolve()
        informado = Path(path)
        candidato = (
            informado.resolve()
            if informado.is_absolute()
            else (raiz / informado).resolve()
        )
        try:
            relativo = candidato.relative_to(raiz)
        except ValueError as exc:
            raise PersistenceValidationError(
                f"Caminho fora da raiz lógica do acervo legado: {path}"
            ) from exc
        return relativo.as_posix()

    def resolve_legacy_path(self: DataPaths, relative_path: str) -> Path:
        """Resolve uma referência relativa à raiz lógica sem permitir escape."""
        if not isinstance(relative_path, str) or not relative_path:
            raise PersistenceValidationError("Referência legada vazia ou inválida")
        relativo = Path(relative_path)
        if relativo.is_absolute():
            raise PersistenceValidationError(
                f"Referência legada deve ser relativa: {relative_path}"
            )
        raiz = self.legacy_root.resolve()
        candidato = (raiz / relativo).resolve()
        try:
            candidato.relative_to(raiz)
        except ValueError as exc:
            raise PersistenceValidationError(
                f"Referência legada escapa da raiz lógica: {relative_path}"
            ) from exc
        return candidato

    @classmethod
    def resolve(
        cls: type[DataPaths],
        *,
        data_dir: Path | str | None = None,
        cache_dir: Path | str | None = None,
        config_dir: Path | str | None = None,
        logs_dir: Path | str | None = None,
        backups_dir: Path | str | None = None,
        legacy_root: Path | str | None = None,
        env: Mapping[str, str] | None = None,
        platform_name: str | None = None,
        home: Path | str | None = None,
    ) -> DataPaths:
        """Resolve os caminhos padrão por plataforma, honrando overrides explícitos."""
        ambiente = os.environ if env is None else env
        sistema = platform.system() if platform_name is None else platform_name
        base_home = _resolve_home(home, ambiente)
        resolved_cache = cls._resolve_cache(
            cache_dir, ambiente, sistema, base_home
        )
        resolved_data = cls._resolve_data(data_dir, ambiente, sistema, base_home)
        resolved_config = (
            Path(config_dir) if config_dir is not None else base_home / ".flowscope"
        )
        resolved_logs = (
            Path(logs_dir)
            if logs_dir is not None
            else resolved_config / NOME_DIRETORIO_LOGS
        )
        resolved_backups = (
            Path(backups_dir)
            if backups_dir is not None
            else resolved_data / NOME_DIRETORIO_BACKUPS
        )
        resolved_legacy = (
            Path(legacy_root) if legacy_root is not None else resolved_cache
        )
        return cls(
            data_dir=resolved_data,
            cache_dir=resolved_cache,
            config_dir=resolved_config,
            logs_dir=resolved_logs,
            backups_dir=resolved_backups,
            legacy_root=resolved_legacy,
        )

    @classmethod
    def for_injected_cache(cls: type[DataPaths], cache_dir: Path | str) -> DataPaths:
        """Cria caminhos isolados para um cache injetado em testes.

        Mantém todos os artefatos dentro do diretório temporário informado,
        sem jamais tocar o banco real do usuário.
        """
        base = Path(cache_dir)
        data_dir = base / "flowscope-data"
        config_dir = base / ".flowscope"
        return cls(
            data_dir=data_dir,
            cache_dir=base,
            config_dir=config_dir,
            logs_dir=config_dir / NOME_DIRETORIO_LOGS,
            backups_dir=data_dir / NOME_DIRETORIO_BACKUPS,
            legacy_root=base,
        )

    @staticmethod
    def _resolve_data(
        override: Path | str | None,
        env: Mapping[str, str],
        sistema: str,
        home: Path,
    ) -> Path:
        """Resolve o diretório persistente de dados conforme a plataforma."""
        if override is not None:
            return Path(override)
        if sistema == "Windows":
            base = env.get("LOCALAPPDATA")
            return (
                Path(base) / "flowscope" / "data"
                if base
                else home / "AppData" / "Local" / "flowscope" / "data"
            )
        if sistema == "Darwin":
            return home / "Library" / "Application Support" / "flowscope"
        base = env.get("XDG_DATA_HOME")
        if base:
            return Path(base) / "flowscope"
        return home / ".local" / "share" / "flowscope"

    @staticmethod
    def _resolve_cache(
        override: Path | str | None,
        env: Mapping[str, str],
        sistema: str,
        home: Path,
    ) -> Path:
        """Resolve o diretório de cache atual, alinhado ao ``CacheManager``."""
        if override is not None:
            return Path(override)
        if sistema == "Windows":
            base = env.get("LOCALAPPDATA")
            return (
                Path(base) / "flowscope" / "cache"
                if base
                else home / "AppData" / "Local" / "flowscope" / "cache"
            )
        if sistema == "Darwin":
            return home / "Library" / "Caches" / "flowscope"
        return home / ".cache" / "flowscope"


def _resolve_home(
    override: Path | str | None, env: Mapping[str, str]
) -> Path:
    """Resolve o home explícito, pelo ambiente informado ou do usuário atual."""
    if override is not None:
        return Path(override)
    for chave in ("HOME", "USERPROFILE"):
        if env.get(chave):
            return Path(str(env[chave]))
    return Path.home()
