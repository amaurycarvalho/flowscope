"""Persistência JSON atômica do mapa mental por ticker."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from pathlib import Path

from flowscope.domain.mapa_mental import MapaMental
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes
from flowscope.infrastructure.mind_map_codec import _mapa_de_dict, _mapa_para_dict

logger = logging.getLogger("flowscope")

DIRETORIO_MIND_MAPS = "mind-maps"
_CARACTERES_INSEGUROS = re.compile(r"[^A-Za-z0-9._-]")


class JsonMindMapStore:
    """Armazena um mapa mental por ticker em JSON com escrita atômica."""

    def __init__(
        self: JsonMindMapStore, cache_dir: Path | None = None
    ) -> None:
        """Inicializa o store no diretório ``mind-maps`` do cache."""
        base = cache_dir if cache_dir is not None else CacheManager().get_cache_dir()
        self._cache_dir = Path(base) / DIRETORIO_MIND_MAPS
        self._lock = threading.Lock()

    def obter(self: JsonMindMapStore, ticker: str) -> MapaMental | None:
        """Lê o mapa do ticker tolerando arquivo ausente ou corrompido."""
        caminho = self.caminho(ticker)
        if not caminho.exists():
            return None
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logger.warning("Mapa mental corrompido: %s", caminho)
            return None
        return _mapa_de_dict(dados, caminho)

    def salvar(self: JsonMindMapStore, mapa: MapaMental) -> None:
        """Grava o mapa do ticker de forma atômica e serializada."""
        with self._lock:
            payload = json.dumps(
                _mapa_para_dict(mapa), ensure_ascii=False, default=str
            ).encode("utf-8")
            _atomic_write_bytes(self.caminho(mapa.ticker), payload)

    def tickers(self: JsonMindMapStore) -> list[str]:
        """Lista os tickers com mapa válido em cache."""
        if not self._cache_dir.is_dir():
            return []
        resultado: list[str] = []
        for caminho in sorted(self._cache_dir.glob("*.json")):
            mapa = self.obter(caminho.stem)
            if mapa is not None:
                resultado.append(mapa.ticker)
        return resultado

    def paths(self: JsonMindMapStore) -> list[Path]:
        """Retorna os caminhos existentes dos arquivos de mapa."""
        if not self._cache_dir.is_dir():
            return []
        return sorted(self._cache_dir.glob("*.json"))

    def tokens_estado(self: JsonMindMapStore) -> list[tuple[str, str]]:
        """Retorna tokens determinísticos ``(ticker, caminho|mtime)`` legados."""
        if not self._cache_dir.is_dir():
            return []
        tokens: list[tuple[str, str]] = []
        for caminho in sorted(self._cache_dir.glob("*.json")):
            try:
                mtime = caminho.stat().st_mtime_ns
                digest = hashlib.sha256(caminho.read_bytes()).hexdigest()
            except OSError:
                mtime = 0
                digest = ""
            ticker = caminho.stem.strip().upper()
            tokens.append(
                (ticker, f"{caminho.as_posix()}|{mtime}|{digest}")
            )
        return tokens

    def caminho(self: JsonMindMapStore, ticker: str) -> Path:
        """Resolve o caminho do arquivo de mapa de um ticker."""
        seguro = _CARACTERES_INSEGUROS.sub("_", ticker.strip().upper())
        return self._cache_dir / f"{seguro}.json"
