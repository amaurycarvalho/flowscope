"""Portas e modelos de domínio da persistência de motores analíticos.

As portas desacoplam os serviços de aplicação da infraestrutura SQLite: gravam
novas execuções sem sobrescrever o histórico, consultam a leitura corrente e o
histórico por identidade lógica, persistem snapshots imutáveis por hash e
validam o acerto de cache pelo fingerprint corrente das entradas.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable

#: Tipo de análise do motor Graham/Buffett completo.
TIPO_GRAHAM_BUFFETT = "graham_buffett"

#: Tipo de análise do perfil simplificado ``GB_SIMPLE_V1``.
TIPO_GB_SIMPLE = "gb_simple"

#: Tipo de análise técnica.
TIPO_TECNICA = "tecnica"

#: Tipo de análise fundamentalista relativa.
TIPO_RELATIVA = "relativa"

#: Origem de um resultado calculado pelo próprio sistema.
ORIGEM_CALCULO = "calculo"

#: Origem de um resultado importado do legado.
ORIGEM_IMPORTADO = "importado"

#: Status de um resultado disponível.
STATUS_AVAILABLE = "available"

#: Status de um resultado válido produzido com dados insuficientes.
STATUS_INSUFFICIENT_DATA = "insufficient_data"

#: Perfil interno do motor Graham/Buffett completo.
PERFIL_COMPLETO = "gb_complete_v1"

#: Estado de acerto de cache por fingerprint.
CACHE_HIT = "hit"

#: Estado em que os dados de entrada mudaram em relação ao persistido.
CACHE_FINGERPRINT_DIVERGENTE = "fingerprint_divergente"

#: Estado em que existe resultado de outra versão de algoritmo.
CACHE_VERSAO_DIVERGENTE = "versao_divergente"

#: Estado em que existe resultado de outro perfil.
CACHE_PERFIL_DIVERGENTE = "perfil_divergente"

#: Estado em que existe resultado importado sem fingerprint.
CACHE_SEM_FINGERPRINT = "sem_fingerprint"

#: Estado em que não existe resultado compatível.
CACHE_AUSENTE = "ausente"


@dataclass(frozen=True)
class RegistroResultado:
    """Execução analítica persistida com identidade, metadados e resultado."""

    resultado: object
    ticker: str
    tipo_analise: str
    perfil: str
    versao_algoritmo: str
    schema_version: str
    status: str = STATUS_AVAILABLE
    origem: str = ORIGEM_CALCULO
    data_referencia: date | None = None
    fingerprint_entradas: str | None = None
    execucao_id: str | None = None
    created_at: datetime | None = None
    executado_em: datetime | None = None
    snapshot_hash: str | None = None
    atualizado_em: datetime | None = None
    payload_json: str | None = None
    preco_referencia: Decimal | None = None
    instrumento_id: int | None = None
    id: int | None = None


@dataclass(frozen=True)
class SnapshotAnalitico:
    """Snapshot analítico imutável endereçado pelo hash do conteúdo."""

    tipo: str
    schema_version: str
    payload: Mapping[str, object]
    criado_em: datetime | None = None
    hash: str = ""


@dataclass(frozen=True)
class ResultadoValidacaoCache:
    """Resultado da validação de leitura por fingerprint das entradas."""

    estado: str
    registro: RegistroResultado | None = None

    @property
    def acerto(self: ResultadoValidacaoCache) -> bool:
        """Indica se há acerto de cache reutilizável."""
        return self.estado == CACHE_HIT and self.registro is not None


@runtime_checkable
class AnaliseResultadoStorePort(Protocol):
    """Contrato de persistência de resultados analíticos versionados."""

    def anexar(self: AnaliseResultadoStorePort, registro: RegistroResultado) -> int:
        """Anexa uma execução ao histórico e devolve o identificador da linha."""
        ...

    def obter_corrente(
        self: AnaliseResultadoStorePort,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        data_referencia: date | None = None,
    ) -> RegistroResultado | None:
        """Retorna a execução corrente compatível com a identidade solicitada."""
        ...

    def historico(
        self: AnaliseResultadoStorePort,
        ticker: str,
        *,
        tipo_analise: str | None = None,
        perfil: str | None = None,
    ) -> list[RegistroResultado]:
        """Retorna o histórico completo em ordem de gravação."""
        ...

    def validar_por_fingerprint(
        self: AnaliseResultadoStorePort,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        fingerprint_corrente: str | None,
        data_referencia: date | None = None,
    ) -> ResultadoValidacaoCache:
        """Valida se existe acerto de cache para o fingerprint corrente."""
        ...

    def listar_registros(
        self: AnaliseResultadoStorePort,
        *,
        tipo_analise: str | None = None,
    ) -> list[RegistroResultado]:
        """Lista todos os registros persistidos para validação de equivalência."""
        ...


@runtime_checkable
class SnapshotAnaliticoPort(Protocol):
    """Contrato de persistência de snapshots analíticos imutáveis."""

    def registrar_snapshot(
        self: SnapshotAnaliticoPort, snapshot: SnapshotAnalitico
    ) -> str:
        """Grava o snapshot de forma idempotente e devolve o hash."""
        ...

    def obter_snapshot(
        self: SnapshotAnaliticoPort, hash_snapshot: str
    ) -> SnapshotAnalitico | None:
        """Recupera o snapshot pelo hash, ou ``None`` quando ausente/inválido."""
        ...


@runtime_checkable
class AnalyticsCodecPort(Protocol):
    """Contrato de preparação de registro a partir do resultado de domínio."""

    def registro_de_resultado(
        self: AnalyticsCodecPort,
        resultado: object,
        *,
        origem: str = ORIGEM_CALCULO,
        status: str | None = None,
        snapshot_hash: str | None = None,
        payload_json: str | None = None,
        executado_em: datetime | None = None,
        created_at: datetime | None = None,
        ticker: str | None = None,
    ) -> RegistroResultado:
        """Monta o registro persistível a partir do resultado."""
        ...


@runtime_checkable
class AnalyticsSourceGate(Protocol):
    """Contrato mínimo do gate de fonte ativa por domínio."""

    def active_source(self: AnalyticsSourceGate, domain: str) -> str:
        """Retorna ``legacy`` ou ``sqlite`` para o domínio informado."""
        ...


__all__ = [
    "CACHE_AUSENTE",
    "CACHE_FINGERPRINT_DIVERGENTE",
    "CACHE_HIT",
    "CACHE_PERFIL_DIVERGENTE",
    "CACHE_SEM_FINGERPRINT",
    "CACHE_VERSAO_DIVERGENTE",
    "ORIGEM_CALCULO",
    "ORIGEM_IMPORTADO",
    "PERFIL_COMPLETO",
    "STATUS_AVAILABLE",
    "STATUS_INSUFFICIENT_DATA",
    "TIPO_GB_SIMPLE",
    "TIPO_GRAHAM_BUFFETT",
    "TIPO_RELATIVA",
    "TIPO_TECNICA",
    "AnaliseResultadoStorePort",
    "AnalyticsCodecPort",
    "AnalyticsSourceGate",
    "RegistroResultado",
    "ResultadoValidacaoCache",
    "SnapshotAnalitico",
    "SnapshotAnaliticoPort",
]
