"""Adaptadores por motor que extraem identidade lógica e codec do resultado.

Cada adaptador conhece o codec de domínio do seu motor, delega a serialização
e reconstrói o resultado sem reprocessar fontes nem alterar critérios.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from flowscope.application.analytics_ports import (
    PERFIL_COMPLETO,
    STATUS_AVAILABLE,
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
)
from flowscope.domain.fundamental.codec import (
    desserializar_resultado,
    resultado_para_dict,
    serializar_resultado,
)
from flowscope.domain.fundamental.models import ResultadoAvaliacao
from flowscope.domain.fundamental_simplificado.codec import (
    avaliacao_para_dict,
    desserializar_avaliacao_simplificada,
    serializar_avaliacao_simplificada,
)
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    SCHEMA_SIMPLIFICADO,
    AvaliacaoSimplificada,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)


@dataclass(frozen=True)
class MetaResultado:
    """Metadados extraídos do resultado de domínio pelo adaptador do motor."""

    tipo_analise: str
    perfil: str
    versao_algoritmo: str
    schema_version: str
    data_referencia: date | None
    fingerprint_entradas: str | None
    execucao_id: str | None
    preco_referencia: Decimal | None
    status: str
    created_at: datetime | None
    executado_em: datetime | None


class ResultadoAdapter(Protocol):
    """Contrato de adaptador/codec de um tipo de análise."""

    tipo_analise: str

    def metadados(
        self: ResultadoAdapter, resultado: object
    ) -> MetaResultado:
        """Extrai a identidade lógica e metadados do resultado."""
        ...

    def para_dict(
        self: ResultadoAdapter, resultado: object
    ) -> dict[str, object]:
        """Retorna o resultado em dicionário JSON preservando tipos."""
        ...

    def serializar(self: ResultadoAdapter, resultado: object) -> str:
        """Serializa o resultado no payload versionado do motor."""
        ...

    def decodificar(
        self: ResultadoAdapter, payload_json: str
    ) -> object:
        """Reconstrói o resultado a partir do payload versionado."""
        ...


def _fingerprint(valor: str | None) -> str | None:
    """Normaliza fingerprint vazio ou ausente como ``None``."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _texto(valor: str | None) -> str | None:
    """Normaliza texto opcional vazio como ``None``."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


class GrahamBuffettAdapter:
    """Adaptador do resultado Graham/Buffett completo."""

    tipo_analise = TIPO_GRAHAM_BUFFETT

    def metadados(
        self: GrahamBuffettAdapter, resultado: object
    ) -> MetaResultado:
        """Extrai identidade do ``ResultadoAvaliacao``."""
        if not isinstance(resultado, ResultadoAvaliacao):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador Graham/Buffett"
            )
        versao = (
            f"{resultado.criteria_version}|{resultado.parameters_version}|"
            f"{resultado.valuation_version}|{resultado.engine_version}"
        )
        momento = resultado.created_at
        return MetaResultado(
            tipo_analise=self.tipo_analise,
            perfil=PERFIL_COMPLETO,
            versao_algoritmo=versao,
            schema_version=str(resultado.schema_version),
            data_referencia=resultado.data_referencia,
            fingerprint_entradas=_fingerprint(resultado.hash_entradas),
            execucao_id=_texto(resultado.execution_id),
            preco_referencia=resultado.preco_referencia,
            status=STATUS_AVAILABLE,
            created_at=momento,
            executado_em=momento,
        )

    def para_dict(
        self: GrahamBuffettAdapter, resultado: object
    ) -> dict[str, object]:
        """Codifica o resultado usando o codec tipado do motor."""
        if not isinstance(resultado, ResultadoAvaliacao):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador Graham/Buffett"
            )
        return resultado_para_dict(resultado)

    def serializar(
        self: GrahamBuffettAdapter, resultado: object
    ) -> str:
        """Serializa o resultado com o codec JSON canônico do motor."""
        if not isinstance(resultado, ResultadoAvaliacao):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador Graham/Buffett"
            )
        return serializar_resultado(resultado)

    def decodificar(
        self: GrahamBuffettAdapter, payload_json: str
    ) -> object:
        """Reconstrói o ``ResultadoAvaliacao`` do payload persistido."""
        return desserializar_resultado(payload_json)


class GrahamBuffettSimplificadoAdapter:
    """Adaptador do resultado ``GB_SIMPLE_V1``."""

    tipo_analise = TIPO_GB_SIMPLE

    def metadados(
        self: GrahamBuffettSimplificadoAdapter, resultado: object
    ) -> MetaResultado:
        """Extrai identidade da ``AvaliacaoSimplificada``."""
        if not isinstance(resultado, AvaliacaoSimplificada):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador simplificado"
            )
        perfil = resultado.perfil or PERFIL_SIMPLIFICADO
        schema = resultado.schema_version or SCHEMA_SIMPLIFICADO
        momento = resultado.created_at or resultado.data_avaliacao
        return MetaResultado(
            tipo_analise=self.tipo_analise,
            perfil=perfil,
            versao_algoritmo="|".join(
                (perfil, str(schema), resultado.config_fingerprint)
            ),
            schema_version=str(schema),
            data_referencia=resultado.data_referencia,
            fingerprint_entradas=_fingerprint(resultado.hash_entradas),
            execucao_id=_texto(resultado.execution_id),
            preco_referencia=resultado.preco_referencia,
            status=STATUS_AVAILABLE,
            created_at=momento,
            executado_em=momento,
        )

    def para_dict(
        self: GrahamBuffettSimplificadoAdapter, resultado: object
    ) -> dict[str, object]:
        """Codifica a avaliação simplificada preservando tipos."""
        if not isinstance(resultado, AvaliacaoSimplificada):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador simplificado"
            )
        return avaliacao_para_dict(resultado)

    def serializar(
        self: GrahamBuffettSimplificadoAdapter, resultado: object
    ) -> str:
        """Serializa a avaliação simplificada com seu codec próprio."""
        if not isinstance(resultado, AvaliacaoSimplificada):
            raise PersistenceValidationError(
                "Resultado incompatível com o adaptador simplificado"
            )
        return serializar_avaliacao_simplificada(resultado)

    def decodificar(
        self: GrahamBuffettSimplificadoAdapter, payload_json: str
    ) -> object:
        """Reconstrói a ``AvaliacaoSimplificada`` do payload persistido."""
        return desserializar_avaliacao_simplificada(payload_json)


__all__ = [
    "GrahamBuffettAdapter",
    "GrahamBuffettSimplificadoAdapter",
    "MetaResultado",
    "ResultadoAdapter",
]
