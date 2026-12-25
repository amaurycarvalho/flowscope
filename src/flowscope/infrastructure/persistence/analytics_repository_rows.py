"""Mapeamento de linhas SQLite para registros analíticos decodificados."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from flowscope.application.analytics_ports import RegistroResultado
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.errors import PersistenceError

COLUNAS_RESULTADO: tuple[str, ...] = (
    "id",
    "instrumento_id",
    "ticker_observado",
    "tipo_analise",
    "perfil",
    "versao_algoritmo",
    "data_referencia",
    "fingerprint_entradas",
    "status",
    "schema_version",
    "origem",
    "preco_referencia",
    "payload_json",
    "executado_em",
    "created_at",
    "snapshot_hash",
)
SELECT_RESULTADO = (
    f"SELECT {', '.join(COLUNAS_RESULTADO)} FROM analise_resultado"
)
ERROS_DECODE = (
    PersistenceError,
    ValueError,
    TypeError,
    KeyError,
    ArithmeticError,
)


@dataclass(frozen=True)
class LinhaAnalitica:
    """Linha bruta persistida de um resultado analítico."""

    id: int
    instrumento_id: int
    ticker_observado: str
    tipo_analise: str
    perfil: str
    versao_algoritmo: str
    data_referencia: str | None
    fingerprint_entradas: str | None
    status: str
    schema_version: str
    origem: str
    preco_referencia: int | None
    payload_json: str
    executado_em: str | None
    created_at: str
    snapshot_hash: str | None


def decodificar_registro(
    codec: AnalyticsCodec,
    linha: sqlite3.Row | tuple[object, ...],
) -> RegistroResultado | None:
    """Decodifica uma linha, retornando ``None`` se o payload for inválido."""
    dados = dict(zip(COLUNAS_RESULTADO, linha, strict=True))
    try:
        resultado = codec.decodificar_payload(
            str(dados["tipo_analise"]),
            str(dados["payload_json"]),
        )
        preco = codec.decodificar_preco(dados["preco_referencia"])
        data_ref = data_de(dados["data_referencia"])
    except ERROS_DECODE:
        return None
    return RegistroResultado(
        resultado=resultado,
        ticker=str(dados["ticker_observado"]),
        tipo_analise=str(dados["tipo_analise"]),
        perfil=str(dados["perfil"]),
        versao_algoritmo=str(dados["versao_algoritmo"]),
        schema_version=str(dados["schema_version"]),
        status=str(dados["status"]),
        origem=str(dados["origem"]),
        data_referencia=data_ref,
        fingerprint_entradas=_texto_ou_none(dados["fingerprint_entradas"]),
        execucao_id=_texto_ou_none(
            getattr(resultado, "execution_id", None)
        ),
        created_at=datetime_de(dados["created_at"]),
        executado_em=datetime_de(dados["executado_em"]),
        snapshot_hash=_texto_ou_none(dados["snapshot_hash"]),
        payload_json=str(dados["payload_json"]),
        preco_referencia=preco,
        instrumento_id=int(dados["instrumento_id"]),
        id=int(dados["id"]),
    )


def linha_bruta(
    linha: sqlite3.Row | tuple[object, ...],
) -> LinhaAnalitica:
    """Monta a representação bruta de uma linha persistida."""
    dados = dict(zip(COLUNAS_RESULTADO, linha, strict=True))
    return LinhaAnalitica(
        id=int(dados["id"]),
        instrumento_id=int(dados["instrumento_id"]),
        ticker_observado=str(dados["ticker_observado"]),
        tipo_analise=str(dados["tipo_analise"]),
        perfil=str(dados["perfil"]),
        versao_algoritmo=str(dados["versao_algoritmo"]),
        data_referencia=_texto_ou_none(dados["data_referencia"]),
        fingerprint_entradas=_texto_ou_none(dados["fingerprint_entradas"]),
        status=str(dados["status"]),
        schema_version=str(dados["schema_version"]),
        origem=str(dados["origem"]),
        preco_referencia=(
            int(dados["preco_referencia"])
            if dados["preco_referencia"] is not None
            else None
        ),
        payload_json=str(dados["payload_json"]),
        executado_em=_texto_ou_none(dados["executado_em"]),
        created_at=str(dados["created_at"]),
        snapshot_hash=_texto_ou_none(dados["snapshot_hash"]),
    )


def iso_data(valor: date | None) -> str | None:
    """Retorna a data opcional em formato ISO."""
    return valor.isoformat() if valor is not None else None


def iso_datetime(valor: datetime | None) -> str | None:
    """Retorna o instante opcional em formato ISO."""
    return valor.isoformat() if valor is not None else None


def _texto_ou_none(valor: object) -> str | None:
    """Normaliza texto opcional vazio como ``None``."""
    if valor is None:
        return None
    texto = str(valor)
    return texto if texto != "" else None


def data_de(valor: object) -> date | None:
    """Interpreta texto ou data opcional em ``date``."""
    if isinstance(valor, date):
        return valor
    if valor is None:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def datetime_de(valor: object) -> datetime | None:
    """Interpreta texto ou data opcional em ``datetime``."""
    if isinstance(valor, datetime):
        return valor
    if valor is None:
        return None
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        return None


__all__ = [
    "COLUNAS_RESULTADO",
    "ERROS_DECODE",
    "SELECT_RESULTADO",
    "LinhaAnalitica",
    "data_de",
    "datetime_de",
    "decodificar_registro",
    "iso_data",
    "iso_datetime",
    "linha_bruta",
]
