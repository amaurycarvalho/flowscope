"""Gerencia o cache em disco de dados baixados e metadados do FlowScope."""

import json
import logging
import platform
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes

logger = logging.getLogger("flowscope")


def _gravar_texto_atomico(path: Path, texto: str) -> None:
    """Grava texto de forma atômica com temporário único (delegação)."""
    _atomic_write_bytes(path, texto.encode("utf-8"))


class CacheManager:
    """Gerencia arquivos de cache em disco com controle de expiração."""

    def __init__(
        self: "CacheManager",
        cache_dir: Path | None = None,
        metadata_store: object | None = None,
    ) -> None:
        """Inicializa o gerenciador de cache com o diretório e metadados."""
        self._cache_dir = cache_dir or self._default_cache_dir()
        self._metadata_store = metadata_store

    @property
    def metadata_store(self: "CacheManager") -> object | None:
        """Retorna o store de metadados gateado, se houver."""
        return self._metadata_store

    def usar_metadata_store(self: "CacheManager", metadata_store: object) -> None:
        """Injeta o store de metadados gateado após a composição."""
        self._metadata_store = metadata_store

    def _default_cache_dir(self: "CacheManager") -> Path:
        system = platform.system()
        if system == "Linux":
            base = Path.home() / ".cache" / "flowscope"
        elif system == "Windows":
            base = Path.home() / "AppData" / "Local" / "flowscope" / "cache"
        elif system == "Darwin":
            base = Path.home() / "Library" / "Caches" / "flowscope"
        else:
            base = Path.home() / ".cache" / "flowscope"
        return base

    def get_cache_dir(self: "CacheManager") -> Path:
        """Retorna o diretório raiz do cache."""
        return self._cache_dir

    def _path_for(self: "CacheManager", d: date) -> Path:
        return self._cache_dir / f"{d.strftime('%Y-%m-%d')}.csv"

    def get(self: "CacheManager", d: date) -> str | None:
        """Retorna o conteúdo em cache para a data, ou None se não existir."""
        path = self._path_for(d)
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    def find_nearest(self: "CacheManager", d: date, max_deviation: int = 7) -> date | None:
        """Busca a data com cache mais próxima da data informada, dentro da tolerância."""
        for delta_days in range(max_deviation + 1):
            for candidate in (d - timedelta(days=delta_days), d + timedelta(days=delta_days)):
                if self._path_for(candidate).exists():
                    return candidate
                if delta_days == 0:
                    break
        return None

    def put(self: "CacheManager", d: date, content: str) -> None:
        """Grava o conteúdo no cache da data informada, de forma atômica."""
        _gravar_texto_atomico(self._path_for(d), content)

    def _meta_path_for(self: "CacheManager", key: str) -> Path:
        return self._cache_dir / f"{key}.json"

    def read_meta(self: "CacheManager", key: str) -> dict[str, object] | None:
        """Lê o registro de metadados da chave, ou ``None`` quando ausente/corrompido."""
        store = self._metadata_store
        if store is not None:
            return store.read_meta(key)  # type: ignore[attr-defined]
        meta_path = self._meta_path_for(key)
        if not meta_path.exists():
            return None
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        return data if isinstance(data, dict) else None

    def write_meta(self: "CacheManager", key: str, payload: dict[str, object]) -> None:
        """Grava o registro de metadados da chave de forma atômica."""
        store = self._metadata_store
        if store is not None:
            store.write_meta(key, payload)  # type: ignore[attr-defined]
            return
        _gravar_texto_atomico(
            self._meta_path_for(key),
            json.dumps(payload, ensure_ascii=False, default=str),
        )

    def invalidate(self: "CacheManager", key: str) -> None:
        """Remove o arquivo de metadados em cache para a chave informada."""
        store = self._metadata_store
        if store is not None:
            store.invalidate(key)  # type: ignore[attr-defined]
            return
        meta_path = self._meta_path_for(key)
        if meta_path.exists():
            meta_path.unlink()

    def get_or_fetch(
        self: "CacheManager",
        key: str,
        ttl_days: int,
        fetch_fn: Callable[[], dict[str, object]],
        *,
        propagate: tuple[type[BaseException], ...] = (),
    ) -> dict[str, object]:
        """Retorna o cache da chave se ainda válido; caso contrário, busca e armazena novo valor.

        Exceções listadas em ``propagate`` não caem no fallback de cache
        armazenado, permitindo que o chamador trate o seu estado parcial.
        """
        data = self.read_meta(key)
        stale: dict[str, object] | None = None
        if data is not None:
            try:
                cached_at = datetime.fromisoformat(str(data["cached_at"]))
                if cached_at.tzinfo is None:
                    cached_at = cached_at.replace(tzinfo=UTC)
                delta = datetime.now(UTC) - cached_at
                if delta.days < ttl_days:
                    return data
                stale = data
            except (KeyError, ValueError, TypeError):
                stale = None
        try:
            result = fetch_fn()
        except propagate:
            raise
        except Exception:
            if stale is not None:
                logger.warning(
                    "Falha ao atualizar cache de %s; servindo valor armazenado",
                    key,
                    exc_info=True,
                )
                return stale
            raise
        payload = {"cached_at": datetime.now(UTC).isoformat(), **result}
        if self._metadata_store is not None:
            self.write_meta(key, payload)
        else:
            _gravar_texto_atomico(
                self._meta_path_for(key),
                json.dumps(payload, indent=2, default=str),
            )
        return payload
