"""Repositórios SQLite do domínio de mercado.

Cada repositório implementa uma porta da aplicação e usa o codec decimal
central. Operações de lote também expõem variantes ``*_em(connection, ...)``
para serem executadas na transação controlada pelo framework de importação.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import PurePosixPath

from flowscope.domain.market import (
    TIPO_ALIAS_CNPJ,
    TIPO_ALIAS_ID_FNET,
    TIPO_ALIAS_ISIN,
    TIPO_ALIAS_TICKER,
    TIPO_ALIAS_TICKER_RAIZ,
    TIPO_ALIAS_TIPO_BDR,
    TIPO_ALIAS_TIPO_FUNDO,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)


def _agora() -> str:
    """Retorna o instante UTC atual em ISO-8601."""
    return datetime.now(UTC).isoformat()


def _iso(valor: date | str | None) -> str | None:
    """Normaliza data/str opcional para ISO."""
    if valor is None:
        return None
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor)


def _data(valor: object) -> date | None:
    """Retorna texto ISO opcional em ``date``."""
    if valor is None or valor == "":
        return None
    return date.fromisoformat(str(valor)[:10])


def _hash_json(payload: object) -> str:
    """Calcula SHA-256 estável de um payload JSON canônico."""
    texto = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _normalizar_alias(tipo: str, valor: str) -> str:
    """Normaliza o valor conforme o tipo de alias."""
    texto = str(valor).strip()
    if tipo in {
        TIPO_ALIAS_TICKER,
        TIPO_ALIAS_TICKER_RAIZ,
        TIPO_ALIAS_ISIN,
        TIPO_ALIAS_TIPO_BDR,
        TIPO_ALIAS_TIPO_FUNDO,
    }:
        return texto.upper()
    return texto


def _validar_relativo(caminho_relativo: str) -> str:
    """Valida que a referência é relativa à raiz lógica do acervo."""
    if not isinstance(caminho_relativo, str) or not caminho_relativo.strip():
        raise PersistenceValidationError("Caminho relativo vazio")
    caminho = PurePosixPath(caminho_relativo)
    if caminho.is_absolute() or ".." in caminho.parts:
        raise PersistenceValidationError(
            f"Caminho relativo inválido: {caminho_relativo!r}"
        )
    return caminho.as_posix()


def _criar_instrumento(
    connection: object,
    *,
    categoria: str | None,
    mercado: str | None,
    agora: str,
) -> int:
    """Insere um instrumento e devolve a chave substituta."""
    cursor = connection.execute(  # type: ignore[attr-defined]
        "INSERT INTO instrumento (categoria, mercado, criado_em, atualizado_em) "
        "VALUES (?, ?, ?, ?)",
        (categoria, mercado, agora, agora),
    )
    return int(cursor.lastrowid)


def _instrumento_por_alias_ativo(
    connection: object, tipo: str, valor: str
) -> int | None:
    """Resolve o instrumento por alias ativo."""
    linha = connection.execute(  # type: ignore[attr-defined]
        "SELECT instrumento_id FROM instrumento_alias "
        "WHERE tipo = ? AND valor = ? AND vigente_ate IS NULL",
        (tipo, _normalizar_alias(tipo, valor)),
    ).fetchone()
    return int(linha[0]) if linha is not None else None


def _atualizar_atributos(
    connection: object,
    instrumento_id: int,
    *,
    categoria: str | None,
    mercado: str | None,
    agora: str,
) -> None:
    """Preenche categoria/mercado sem apagar atributos existentes."""
    connection.execute(  # type: ignore[attr-defined]
        "UPDATE instrumento SET categoria = COALESCE(?, categoria), "
        "mercado = COALESCE(?, mercado), atualizado_em = ? WHERE id = ?",
        (categoria, mercado, agora, instrumento_id),
    )


def _fechar_alias_ativo(
    connection: object, tipo: str, valor: str, *, observado_em: str
) -> None:
    """Encerra a vigência de um alias ativo, preservando o histórico."""
    connection.execute(  # type: ignore[attr-defined]
        "UPDATE instrumento_alias SET vigente_ate = ? "
        "WHERE tipo = ? AND valor = ? AND vigente_ate IS NULL",
        (observado_em, tipo, valor),
    )


def _salvar_alias(
    connection: object,
    instrumento_id: int,
    *,
    tipo: str,
    valor: str,
    fonte: str,
    observado_em: str,
    vigente_desde: str | None = None,
    vigente_ate: str | None = None,
) -> None:
    """Grava um alias ativo/histórico, encerrando conflito de outro instrumento."""
    normalizado = _normalizar_alias(tipo, valor)
    if not normalizado:
        return
    ativo_id = _instrumento_por_alias_ativo(connection, tipo, normalizado)
    if ativo_id == instrumento_id:
        connection.execute(  # type: ignore[attr-defined]
            "UPDATE instrumento_alias SET fonte = ?, observado_em = ? "
            "WHERE tipo = ? AND valor = ? AND vigente_ate IS NULL",
            (fonte, observado_em, tipo, normalizado),
        )
        return
    if ativo_id is not None:
        _fechar_alias_ativo(
            connection, tipo, normalizado, observado_em=observado_em
        )
    connection.execute(  # type: ignore[attr-defined]
        "INSERT INTO instrumento_alias "
        "(instrumento_id, tipo, valor, fonte, observado_em, vigente_desde, "
        "vigente_ate, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            instrumento_id,
            tipo,
            normalizado,
            fonte,
            observado_em,
            vigente_desde or observado_em,
            vigente_ate,
            observado_em,
        ),
    )


def _registrar_ticker(
    connection: object,
    instrumento_id: int,
    ticker: str,
    *,
    fonte: str,
    observado_em: str,
) -> None:
    """Registra o ticker atual, encerrando o ticker anterior do instrumento."""
    normalizado = _normalizar_alias(TIPO_ALIAS_TICKER, ticker)
    if not normalizado:
        return
    linha = connection.execute(  # type: ignore[attr-defined]
        "SELECT valor FROM instrumento_alias WHERE instrumento_id = ? "
        "AND tipo = ? AND vigente_ate IS NULL",
        (instrumento_id, TIPO_ALIAS_TICKER),
    ).fetchone()
    if linha is not None and str(linha[0]) != normalizado:
        _fechar_alias_ativo(
            connection, TIPO_ALIAS_TICKER, str(linha[0]), observado_em=observado_em
        )
    _salvar_alias(
        connection,
        instrumento_id,
        tipo=TIPO_ALIAS_TICKER,
        valor=normalizado,
        fonte=fonte,
        observado_em=observado_em,
    )


def _garantir_instrumento(
    connection: object,
    *,
    ticker: str | None = None,
    tipo: str = TIPO_ALIAS_TICKER,
    categoria: str | None = None,
    mercado: str | None = None,
    fonte: str = "B3",
    observado_em: str | None = None,
) -> int:
    """Resolve ou cria o instrumento pelo alias, preenchendo atributos."""
    agora = observado_em or _agora()
    if ticker is not None:
        existente = _instrumento_por_alias_ativo(connection, tipo, ticker)
        if existente is not None:
            _atualizar_atributos(
                connection,
                existente,
                categoria=categoria,
                mercado=mercado,
                agora=agora,
            )
            return existente
    instrumento_id = _criar_instrumento(
        connection, categoria=categoria, mercado=mercado, agora=agora
    )
    if ticker is not None:
        _salvar_alias(
            connection,
            instrumento_id,
            tipo=tipo,
            valor=ticker,
            fonte=fonte,
            observado_em=agora,
        )
    return instrumento_id


def _resolver_ou_criar_identidade(
    connection: object,
    ticker: str,
    *,
    id_fnet: str,
    cnpj: str | None,
    fonte: str,
    observado_em: str,
) -> int:
    """Localiza o instrumento por idFNET/CNPJ/ticker, ou cria um novo."""
    for tipo, valor in (
        (TIPO_ALIAS_ID_FNET, id_fnet),
        (TIPO_ALIAS_CNPJ, cnpj),
        (TIPO_ALIAS_TICKER, ticker),
    ):
        if valor:
            existente = _instrumento_por_alias_ativo(connection, tipo, valor)
            if existente is not None:
                return existente
    return _criar_instrumento(connection, categoria=None, mercado=None, agora=observado_em)
