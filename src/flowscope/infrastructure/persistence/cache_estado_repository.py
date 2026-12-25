"""Repositório SQLite dos metadados de frescor dos caches condicionais.

Os metadados de frescor, validadores e políticas ficam em ``cache_estado``;
payloads permanecem em arquivos JSON atômicos referenciados por
``payload_relativo``. Metadado órfão ou payload ausente é tratado como ausência.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.conditional_cache_types import _atomic_write_bytes
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.errors import PersistenceError

logger = logging.getLogger("flowscope")

_DIR_PAYLOADS = "cache_estado_payloads"

_META_TIMESTAMPS = (
    "cached_at",
    "fetched_at",
    "revalidated_at",
    "downloaded_at",
)
_META_KEYS = frozenset(
    (*_META_TIMESTAMPS, "validators", "parser_version", "schema_version",
     "ttl_seconds", "retention_days")
)
_DOMINIOS = (
    ("portfolio_", "mercado", "portfolio"),
    ("fundos_listados_", "mercado", "fundos_listados"),
    ("fund_resolution_", "mercado", "fund_resolution"),
    ("fund_classes_", "mercado", "fund_classes"),
    ("codecvm_", "mercado", "codecvm"),
    ("fund_identity_fresh_", "mercado", "fund_identity_fresh"),
    ("index_history_", "mercado", "index_history"),
    ("b3_emprestimos_", "mercado", "b3_emprestimos"),
    ("fundamentus_", "fundamentus", "fundamentus"),
    ("cvm_", "cvm", "cvm"),
)


def classificar_chave(chave: str) -> tuple[str, str]:
    """Deriva domínio/dataset da chave de cache."""
    for prefixo, dominio, dataset in _DOMINIOS:
        if chave.startswith(prefixo):
            return dominio, dataset
    if "_" in chave:
        return "cache", chave.split("_", 1)[0]
    return "cache", chave


def _canonical_json(value: object) -> str:
    """Serializa de forma estável para hash de payload."""
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
    except (TypeError, ValueError):
        return json.dumps({}, ensure_ascii=False)


def separar_meta_payload(
    dados: Mapping[str, object],
) -> tuple[dict[str, object], dict[str, object]]:
    """Separa metadados de frescor dos campos de payload."""
    meta: dict[str, object] = {}
    payload: dict[str, object] = {}
    for chave, valor in dados.items():
        if chave in _META_KEYS:
            if chave == "validators":
                meta[chave] = dict(valor) if isinstance(valor, Mapping) else {}
            else:
                meta[chave] = valor
        else:
            payload[chave] = valor
    return meta, payload


class CacheEstadoRepository:
    """Implementação SQLite da porta de metadados de frescor."""

    def __init__(
        self: CacheEstadoRepository,
        manager: DatabaseManager,
        cache_dir: Path | str,
        *,
        now: object | None = None,
    ) -> None:
        """Recebe o gerenciador, o diretório de cache e o relógio."""
        self._manager = manager
        self._cache_dir = Path(cache_dir)
        self._now = now or (lambda: datetime.now(UTC))

    def read_meta(
        self: CacheEstadoRepository, key: str
    ) -> dict[str, object] | None:
        """Lê o metadado e o payload associado, ou ``None`` se ausente."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT chave, dominio, dataset, parser_version, schema_version, "
                "cached_at, fetched_at, revalidated_at, downloaded_at, "
                "ttl_seconds, retention_days, validators_json, payload_relativo "
                "FROM cache_estado WHERE chave = ?",
                (key,),
            ).fetchone()
        if linha is None:
            return None
        try:
            return self._montar_registro(linha)
        except (ValueError, TypeError, OSError, json.JSONDecodeError):
            logger.warning(
                "cache_estado: registro inválido para %s; tratando como ausente",
                key,
                exc_info=True,
            )
            return None

    def _montar_registro(
        self: CacheEstadoRepository, linha: tuple[object, ...]
    ) -> dict[str, object] | None:
        """Reconstrói o dicionário legado a partir da linha e do payload."""
        meta = self._meta_de_linha(linha)
        payload_relativo = linha[12]
        if payload_relativo is None:
            return meta
        caminho = self._resolver_payload(str(payload_relativo))
        if not caminho.exists():
            logger.warning(
                "cache_estado: payload ausente para %s; tratando como ausente",
                linha[0],
            )
            return None
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(dados, dict):
            return None
        return {**dados, **meta}

    def _meta_de_linha(
        self: CacheEstadoRepository, linha: tuple[object, ...]
    ) -> dict[str, object]:
        """Extrai os metadados de frescor da linha SQLite."""
        meta: dict[str, object] = {"cached_at": str(linha[5])}
        for indice, campo in (
            (6, "fetched_at"),
            (7, "revalidated_at"),
            (8, "downloaded_at"),
        ):
            if linha[indice] is not None:
                meta[campo] = str(linha[indice])
        if linha[3]:
            meta["parser_version"] = str(linha[3])
        if linha[4] is not None:
            meta["schema_version"] = int(linha[4])
        if linha[9] is not None:
            meta["ttl_seconds"] = int(linha[9])
        if linha[10] is not None:
            meta["retention_days"] = int(linha[10])
        validators = json.loads(str(linha[11] or "{}"))
        if isinstance(validators, dict) and validators:
            meta["validators"] = validators
        return meta

    def write_meta(
        self: CacheEstadoRepository,
        key: str,
        payload: Mapping[str, object],
    ) -> None:
        """Grava payload atômico e metadado transacional em transação curta."""
        meta, extra = separar_meta_payload(payload)
        payload_relativo, criado = self._gravar_payload(key, extra)
        anterior: str | None = None
        try:
            with self._manager.write_transaction() as conn:
                linha = conn.execute(
                    "SELECT payload_relativo FROM cache_estado WHERE chave = ?",
                    (key,),
                ).fetchone()
                anterior = str(linha[0]) if linha and linha[0] else None
                self._upsert_em(conn, key, meta, payload_relativo)
        except PersistenceError:
            if criado and payload_relativo is not None:
                self._remover_payload(payload_relativo)
            raise
        if anterior and anterior != payload_relativo:
            self._remover_payload(anterior)

    def gravar_em(
        self: CacheEstadoRepository,
        conn: object,
        key: str,
        payload: Mapping[str, object],
    ) -> None:
        """Grava metadado/payload na transação recebida (importação)."""
        meta, extra = separar_meta_payload(payload)
        payload_relativo, _ = self._gravar_payload(key, extra)
        self._upsert_em(conn, key, meta, payload_relativo)

    def _upsert_em(
        self: CacheEstadoRepository,
        conn: object,
        key: str,
        meta: Mapping[str, object],
        payload_relativo: str | None,
    ) -> None:
        """Faz upsert da linha de metadados na conexão recebida."""
        dominio, dataset = classificar_chave(key)
        cached_at = (
            meta.get("cached_at")
            or meta.get("fetched_at")
            or meta.get("downloaded_at")
            or meta.get("revalidated_at")
            or self._now().isoformat()  # type: ignore[attr-defined]
        )
        validators = meta.get("validators")
        conn.execute(  # type: ignore[attr-defined]
            "INSERT INTO cache_estado "
            "(chave, dominio, dataset, parser_version, schema_version, "
            "cached_at, fetched_at, revalidated_at, downloaded_at, "
            "ttl_seconds, retention_days, validators_json, payload_relativo, "
            "atualizado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(chave) DO UPDATE SET "
            "dominio = excluded.dominio, dataset = excluded.dataset, "
            "parser_version = excluded.parser_version, "
            "schema_version = excluded.schema_version, "
            "cached_at = excluded.cached_at, "
            "fetched_at = excluded.fetched_at, "
            "revalidated_at = excluded.revalidated_at, "
            "downloaded_at = excluded.downloaded_at, "
            "ttl_seconds = excluded.ttl_seconds, "
            "retention_days = excluded.retention_days, "
            "validators_json = excluded.validators_json, "
            "payload_relativo = excluded.payload_relativo, "
            "atualizado_em = excluded.atualizado_em",
            (
                key,
                dominio,
                dataset,
                str(meta.get("parser_version") or ""),
                _int_ou_none(meta.get("schema_version")),
                str(cached_at),
                _str_ou_none(meta.get("fetched_at")),
                _str_ou_none(meta.get("revalidated_at")),
                _str_ou_none(meta.get("downloaded_at")),
                _int_ou_none(meta.get("ttl_seconds")),
                _int_ou_none(meta.get("retention_days")),
                _canonical_json(validators if isinstance(validators, Mapping) else {}),
                payload_relativo,
                self._now().isoformat(),  # type: ignore[attr-defined]
            ),
        )

    def _gravar_payload(
        self: CacheEstadoRepository, key: str, extra: Mapping[str, object]
    ) -> tuple[str | None, bool]:
        """Grava os campos de payload em arquivo atômico, se houver."""
        if not extra:
            return None, False
        conteudo = _canonical_json(extra)
        digest = hashlib.sha256(
            f"{key}|{conteudo}".encode()
        ).hexdigest()
        relativo = f"{_DIR_PAYLOADS}/{digest}.json"
        caminho = self._cache_dir / relativo
        existia = caminho.exists()
        _atomic_write_bytes(caminho, conteudo.encode("utf-8"))
        return relativo, not existia

    def _remover_payload(
        self: CacheEstadoRepository, relativo: str
    ) -> None:
        """Remove um arquivo de payload referenciado, se seguro."""
        try:
            caminho = self._resolver_payload(relativo)
        except ValueError:
            return
        try:
            if caminho.exists():
                caminho.unlink()
        except OSError:
            logger.warning(
                "cache_estado: falha ao remover payload %s", relativo
            )

    def _resolver_payload(self: CacheEstadoRepository, relativo: str) -> Path:
        """Resolve o caminho relativo do payload sem permitir escape."""
        raiz = self._cache_dir.resolve()
        candidato = (raiz / relativo).resolve()
        try:
            candidato.relative_to(raiz)
        except ValueError as exc:
            raise ValueError(
                f"Caminho de payload fora do cache: {relativo}"
            ) from exc
        return candidato

    def invalidate(self: CacheEstadoRepository, key: str) -> None:
        """Remove metadado e payload associado de forma consistente."""
        with self._manager.write_transaction() as conn:
            linha = conn.execute(
                "SELECT payload_relativo FROM cache_estado WHERE chave = ?",
                (key,),
            ).fetchone()
            payload_relativo = str(linha[0]) if linha and linha[0] else None
            conn.execute("DELETE FROM cache_estado WHERE chave = ?", (key,))
        if payload_relativo:
            self._remover_payload(payload_relativo)

    def listar(self: CacheEstadoRepository) -> dict[str, dict[str, object]]:
        """Lista os registros válidos indexados pela chave."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT chave, dominio, dataset, parser_version, schema_version, "
                "cached_at, fetched_at, revalidated_at, downloaded_at, "
                "ttl_seconds, retention_days, validators_json, payload_relativo "
                "FROM cache_estado ORDER BY chave"
            ).fetchall()
        registros: dict[str, dict[str, object]] = {}
        for linha in linhas:
            try:
                registro = self._montar_registro(linha)
            except (ValueError, TypeError, OSError, json.JSONDecodeError):
                registro = None
            if registro is not None:
                registros[str(linha[0])] = registro
        return registros

    def listar_chaves(self: CacheEstadoRepository) -> set[str]:
        """Lista todas as chaves presentes em ``cache_estado``."""
        with self._manager.connection() as conn:
            linhas = conn.execute("SELECT chave FROM cache_estado").fetchall()
        return {str(linha[0]) for linha in linhas}


def _int_ou_none(valor: object) -> int | None:
    """Retorna um inteiro ou ``None``."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    return None


def _str_ou_none(valor: object) -> str | None:
    """Retorna texto ou ``None``."""
    if valor is None:
        return None
    return str(valor)


__all__ = [
    "CacheEstadoRepository",
    "classificar_chave",
    "separar_meta_payload",
]
