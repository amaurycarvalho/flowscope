"""Store JSONL append-only do histórico simplificado."""

from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from flowscope.domain.fundamental_simplificado.codec import (
    avaliacao_de_dict,
    serializar_avaliacao_simplificada,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.conditional_cache_types import (
    _atomic_write_bytes,
)

logger = logging.getLogger("flowscope")

DIRETORIO_FUNDAMENTAL_RATINGS_SIMPLES = "fundamental-ratings-simple"
_CARACTERES_INSEGUROS = re.compile(r"[^A-Za-z0-9._-]")
_LOCKS: dict[Path, threading.Lock] = {}
_LOCKS_GUARDA = threading.Lock()


def _lock_de(caminho: Path) -> threading.Lock:
    """Retorna um lock por arquivo para serializar escritas no processo."""
    with _LOCKS_GUARDA:
        if caminho not in _LOCKS:
            _LOCKS[caminho] = threading.Lock()
        return _LOCKS[caminho]


class JsonFundamentalSimplificadoStore:
    """Persiste avaliações simplificadas em JSONL append-only por ticker."""

    def __init__(
        self: JsonFundamentalSimplificadoStore,
        cache_dir: Path | None = None,
        *,
        now: object | None = None,
    ) -> None:
        """Inicializa o store no diretório ``fundamental-ratings-simple``."""
        base = cache_dir if cache_dir is not None else CacheManager().get_cache_dir()
        self._cache_dir = Path(base) / DIRETORIO_FUNDAMENTAL_RATINGS_SIMPLES
        self._now = now

    @property
    def diretorio(self: JsonFundamentalSimplificadoStore) -> Path:
        """Retorna o diretório raiz do store."""
        return self._cache_dir

    def caminho(
        self: JsonFundamentalSimplificadoStore, ticker: str
    ) -> Path:
        """Resolve o caminho do JSONL do ticker."""
        seguro = _CARACTERES_INSEGUROS.sub("_", ticker.strip().upper())
        return self._cache_dir / f"{seguro}.jsonl"

    def registrar(
        self: JsonFundamentalSimplificadoStore, *args: object
    ) -> None:
        """Acrescenta uma execução ao histórico sem sobrescrever linhas.

        Uso: ``registrar(resultado)`` ou ``registrar(ticker, resultado)``.
        """
        resultado, ticker = self._normalizar_argumentos(args)
        caminho = self.caminho(ticker)
        linha = serializar_avaliacao_simplificada(resultado).encode("utf-8")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        lock = _lock_de(caminho)
        with lock:
            existente = caminho.read_bytes() if caminho.exists() else b""
            if existente and not existente.endswith(b"\n"):
                existente += b"\n"
            _atomic_write_bytes(caminho, existente + linha + b"\n")

    adicionar = registrar
    salvar = registrar

    @staticmethod
    def _normalizar_argumentos(
        args: tuple[object, ...],
    ) -> tuple[AvaliacaoSimplificada, str]:
        """Normaliza as assinaturas aceitas de escrita."""
        if len(args) == 1 and isinstance(args[0], AvaliacaoSimplificada):
            return args[0], args[0].ticker
        if (
            len(args) == 2
            and isinstance(args[0], str)
            and isinstance(args[1], AvaliacaoSimplificada)
        ):
            return args[1], args[0]
        raise TypeError(
            "Use registrar(resultado) ou registrar(ticker, resultado)"
        )

    def historico(
        self: JsonFundamentalSimplificadoStore,
        ticker: str,
        *,
        incluir_invalidos: bool = False,
    ) -> list[AvaliacaoSimplificada] | list[object]:
        """Retorna as execuções válidas em ordem de append."""
        caminho = self.caminho(ticker)
        if not caminho.exists():
            return []
        try:
            linhas = caminho.read_text(encoding="utf-8").splitlines()
        except OSError:
            logger.warning(
                "Falha ao ler histórico de ratings simplificados: %s", caminho
            )
            return []
        return self._decodificar_linhas(linhas, incluir_invalidos)

    listar = historico

    @staticmethod
    def _decodificar_linhas(
        linhas: Iterable[str], incluir_invalidos: bool
    ) -> list:
        """Decodifica linhas válidas e tolera corrupção parcial."""
        resultado: list = []
        for numero, linha in enumerate(linhas, start=1):
            if not linha.strip():
                continue
            try:
                dados = json.loads(linha)
                objeto = avaliacao_de_dict(dados)
                resultado.append(objeto)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                logger.warning(
                    "Linha inválida ignorada no histórico simplificado (linha %s)",
                    numero,
                )
                if incluir_invalidos:
                    resultado.append(linha)
        return resultado

    def _validos(
        self: JsonFundamentalSimplificadoStore, ticker: str
    ) -> list[AvaliacaoSimplificada]:
        """Retorna apenas resultados válidos do histórico do ticker."""
        return [
            item
            for item in self.historico(ticker)
            if isinstance(item, AvaliacaoSimplificada)
        ]

    def obter(
        self: JsonFundamentalSimplificadoStore,
        ticker: str,
        data_referencia: date | None = None,
    ) -> AvaliacaoSimplificada | None:
        """Retorna a execução mais recente aplicável à data de referência."""
        historico = self._validos(ticker)
        if not historico:
            return None
        if data_referencia is None:
            return historico[-1]
        return self._selecionar_por_data(historico, data_referencia)

    ultima = obter

    @staticmethod
    def _selecionar_por_data(
        historico: list[AvaliacaoSimplificada], data_referencia: date
    ) -> AvaliacaoSimplificada | None:
        """Escolhe a última execução exata ou anterior à data."""
        exatos = [
            item
            for item in historico
            if item.data_referencia == data_referencia
        ]
        if exatos:
            return exatos[-1]
        anteriores = [
            item
            for item in historico
            if item.data_referencia is not None
            and item.data_referencia <= data_referencia
        ]
        return anteriores[-1] if anteriores else None

    def obter_exato(
        self: JsonFundamentalSimplificadoStore,
        ticker: str,
        data_referencia: date,
    ) -> AvaliacaoSimplificada | None:
        """Retorna a última execução daquela data exata, se existir."""
        candidatos = [
            item
            for item in self.historico(ticker)
            if isinstance(item, AvaliacaoSimplificada)
            and item.data_referencia == data_referencia
        ]
        return candidatos[-1] if candidatos else None

    def auditar(
        self: JsonFundamentalSimplificadoStore,
        ticker: str,
        data_referencia: date | None = None,
    ) -> AvaliacaoSimplificada | None:
        """Alias de consulta para auditoria por ticker e data."""
        return self.obter(ticker, data_referencia)

    def tickers(self: JsonFundamentalSimplificadoStore) -> list[str]:
        """Lista tickers com arquivo JSONL existente."""
        if not self._cache_dir.is_dir():
            return []
        return sorted(path.stem for path in self._cache_dir.glob("*.jsonl"))

    def compactar(
        self: JsonFundamentalSimplificadoStore,
        ticker: str,
        *,
        manter_ultimas: int | None = None,
        antes_de: date | None = None,
    ) -> int:
        """Compacta explicitamente o JSONL, retornando linhas descartadas."""
        caminho = self.caminho(ticker)
        if not caminho.exists():
            return 0
        itens = self._filtrar_compactacao(
            self._validos(ticker), manter_ultimas, antes_de
        )
        return self._gravar_compactacao(caminho, itens)

    @staticmethod
    def _filtrar_compactacao(
        itens: list[AvaliacaoSimplificada],
        manter_ultimas: int | None,
        antes_de: date | None,
    ) -> list[AvaliacaoSimplificada]:
        """Aplica os critérios explícitos de retenção da compactação."""
        if manter_ultimas is not None:
            itens = itens[-manter_ultimas:] if manter_ultimas > 0 else []
        if antes_de is None:
            return itens
        return [
            item
            for item in itens
            if item.data_referencia is None
            or item.data_referencia >= antes_de
        ]

    def _gravar_compactacao(
        self: JsonFundamentalSimplificadoStore,
        caminho: Path,
        itens: list[AvaliacaoSimplificada],
    ) -> int:
        """Regrava o arquivo compactado sob lock e retorna linhas removidas."""
        lock = _lock_de(caminho)
        with lock:
            original = [
                linha
                for linha in caminho.read_text(encoding="utf-8").splitlines()
                if linha.strip()
            ]
            removidas = max(0, len(original) - len(itens))
            conteudo = "".join(
                f"{serializar_avaliacao_simplificada(item)}\n"
                for item in itens
            )
            _atomic_write_bytes(caminho, conteudo.encode("utf-8"))
        return removidas


JsonFundamentalRatingStoreSimplificado = JsonFundamentalSimplificadoStore
JsonFundamentalSimplifiedRatingStore = JsonFundamentalSimplificadoStore

__all__ = [
    "DIRETORIO_FUNDAMENTAL_RATINGS_SIMPLES",
    "JsonFundamentalRatingStoreSimplificado",
    "JsonFundamentalSimplificadoStore",
    "JsonFundamentalSimplifiedRatingStore",
]
