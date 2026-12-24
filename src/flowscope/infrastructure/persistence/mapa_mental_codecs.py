"""Codec canônico do mapa mental (payload versionado e decodificação tolerante).

O payload reutiliza o codec de domínio existente e é gravado como JSON
canônico determinístico; a leitura reconstrói o mapa sem recálculo e tolera
payload corrompido. ``float`` só é aceito na confiança aproximada do elemento.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import replace
from pathlib import Path

from flowscope.domain.mapa_mental import MapaMental
from flowscope.infrastructure.mind_map_codec import _mapa_de_dict, _mapa_para_dict
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.mapa_mental_decimals import (
    mapa_mental_codec,
)
from flowscope.infrastructure.persistence.qualitativas_codecs import (
    QualitativeCodec,
)

logger = logging.getLogger("flowscope")


def normalizar_ticker(ticker: str) -> str:
    """Normaliza o ticker persistido para maiúsculas sem espaços externos."""
    return str(ticker or "").strip().upper()


class MindMapCodec:
    """Serialização canônica, hash e decodificação tolerante do mapa mental."""

    def __init__(
        self: MindMapCodec, decimal_codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o codec decimal central da capability."""
        self._decimal = decimal_codec or mapa_mental_codec()

    @property
    def decimal_codec(self: MindMapCodec) -> DecimalCodec:
        """Retorna o codec decimal central associado."""
        return self._decimal

    def serializar_dict(self: MindMapCodec, mapa: MapaMental) -> dict[str, object]:
        """Monta o dicionário versionado do mapa, validando floats financeiros."""
        dados = _mapa_para_dict(mapa)
        _validar_sem_float_fora_confianca(dados)
        return dados

    def serializar(self: MindMapCodec, mapa: MapaMental) -> str:
        """Serializa o mapa em JSON canônico e determinístico."""
        return json.dumps(
            self.serializar_dict(mapa),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )

    def hash_conteudo(self: MindMapCodec, mapa: MapaMental) -> str:
        """Calcula o SHA-256 do payload canônico do mapa."""
        return _sha256(self.serializar(mapa))

    def decodificar(
        self: MindMapCodec, payload_json: str, *, ticker: str | None = None
    ) -> MapaMental | None:
        """Reconstrói o mapa do payload, retornando ``None`` se corrompido."""
        try:
            dados = json.loads(payload_json)
        except (json.JSONDecodeError, TypeError, ValueError):
            logger.warning("Registro de mapa mental corrompido: %s", ticker)
            return None
        mapa = _mapa_de_dict(dados, Path(f"<sqlite:{ticker or 'mapa'}>"))
        if mapa is None:
            return None
        if ticker is not None and mapa.ticker != normalizar_ticker(ticker):
            logger.warning(
                "Registro de mapa mental com ticker divergente: %s", ticker
            )
            return None
        return mapa

    def normalizar_mapa(self: MindMapCodec, mapa: MapaMental) -> MapaMental:
        """Normaliza o ticker do mapa antes da persistência."""
        ticker = normalizar_ticker(mapa.ticker)
        if not ticker:
            raise PersistenceValidationError("Mapa mental sem ticker")
        return replace(mapa, ticker=ticker)

    def codificar_confianca(self: MindMapCodec, valor: object) -> float | None:
        """Codifica a confiança aproximada do elemento para REAL."""
        if valor is None:
            return None
        codificado = self._decimal.encode(
            "mapa_mental_elemento", "confianca", valor
        )
        return float(codificado)

    def decodificar_confianca(self: MindMapCodec, valor: object) -> float:
        """Decodifica a confiança REAL persistida do elemento."""
        decimal = self._decimal.decode(
            "mapa_mental_elemento", "confianca", valor
        )
        return float(decimal)


def _sha256(texto: str) -> str:
    """Calcula SHA-256 hexadecimal de um texto UTF-8."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _validar_sem_float_fora_confianca(valor: object, chave: str = "") -> None:
    """Rejeita ``float`` fora do campo permitido de confiança aproximada."""
    if isinstance(valor, float) and chave != "confianca":
        raise PersistenceDecimalError(
            "Valor float não é permitido em payload financeiro"
        )
    if isinstance(valor, dict):
        for nome, item in valor.items():
            _validar_sem_float_fora_confianca(item, str(nome))
    elif isinstance(valor, (list, tuple)):
        for item in valor:
            _validar_sem_float_fora_confianca(item, chave)


__all__ = [
    "MindMapCodec",
    "QualitativeCodec",
    "normalizar_ticker",
]
