"""Codec central de registro, validação e decodificação de resultados."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from flowscope.application.analytics_ports import (
    ORIGEM_CALCULO,
    ORIGEM_IMPORTADO,
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
    RegistroResultado,
)
from flowscope.domain.fundamental.models import ResultadoAvaliacao
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)
from flowscope.infrastructure.persistence.analytics_adapters import (
    GrahamBuffettAdapter,
    GrahamBuffettSimplificadoAdapter,
    MetaResultado,
    ResultadoAdapter,
)
from flowscope.infrastructure.persistence.analytics_decimals import (
    analytics_codec,
)
from flowscope.infrastructure.persistence.analytics_snapshot_codec import (
    hash_snapshot,
    payload_snapshot_json,
    snapshot_com_hash,
    snapshot_de_payload,
)
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)


class AnalyticsCodec:
    """Registro de adaptadores e codec central de uma execução analítica."""

    def __init__(
        self: AnalyticsCodec,
        *,
        decimal_codec: DecimalCodec | None = None,
        adapters: tuple[ResultadoAdapter, ...] | None = None,
    ) -> None:
        """Inicializa o codec com os adaptadores de motor suportados."""
        self._decimal = decimal_codec or analytics_codec()
        selecionados = adapters or (
            GrahamBuffettAdapter(),
            GrahamBuffettSimplificadoAdapter(),
        )
        self._adapters: dict[str, ResultadoAdapter] = {
            adapter.tipo_analise: adapter for adapter in selecionados
        }

    @property
    def decimal_codec(self: AnalyticsCodec) -> DecimalCodec:
        """Retorna o codec decimal central associado."""
        return self._decimal

    def registrar_adapter(self: AnalyticsCodec, adapter: ResultadoAdapter) -> None:
        """Registra um adaptador para um novo tipo de análise."""
        self._adapters[adapter.tipo_analise] = adapter

    def adapter_de(
        self: AnalyticsCodec, resultado: object
    ) -> ResultadoAdapter:
        """Seleciona o adaptador compatível com o objeto de resultado."""
        if isinstance(resultado, ResultadoAvaliacao):
            return self._adapters[TIPO_GRAHAM_BUFFETT]
        if isinstance(resultado, AvaliacaoSimplificada):
            return self._adapters[TIPO_GB_SIMPLE]
        raise PersistenceValidationError(
            "Tipo de resultado analítico sem adaptador registrado"
        )

    def adapter_por_tipo(
        self: AnalyticsCodec, tipo_analise: str
    ) -> ResultadoAdapter:
        """Retorna o adaptador registrado para o tipo de análise."""
        try:
            return self._adapters[tipo_analise]
        except KeyError as exc:
            raise PersistenceValidationError(
                f"Tipo de análise sem adaptador registrado: {tipo_analise}"
            ) from exc

    def codificar_preco(
        self: AnalyticsCodec, valor: Decimal | None
    ) -> int | None:
        """Codifica o preço de referência escalado pelo componente central."""
        if valor is None:
            return None
        return int(
            self._decimal.encode(
                "analise_resultado", "preco_referencia", valor
            )
        )

    def decodificar_preco(
        self: AnalyticsCodec, valor: object
    ) -> Decimal | None:
        """Decodifica o preço de referência escalado para ``Decimal``."""
        if valor is None:
            return None
        return self._decimal.decode(
            "analise_resultado", "preco_referencia", valor
        )

    def validar_resultado(self: AnalyticsCodec, resultado: object) -> None:
        """Valida que o resultado não carrega ``float`` em seu payload."""
        adapter = self.adapter_de(resultado)
        self._validar_sem_float(adapter.para_dict(resultado))

    def serializar_resultado(
        self: AnalyticsCodec, resultado: object
    ) -> str:
        """Valida e serializa o resultado no payload canônico do motor."""
        self.validar_resultado(resultado)
        return self.adapter_de(resultado).serializar(resultado)

    def registro_de_resultado(
        self: AnalyticsCodec,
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
        """Monta o registro persistível a partir do resultado de domínio."""
        adapter = self.adapter_de(resultado)
        self._validar_sem_float(adapter.para_dict(resultado))
        meta = adapter.metadados(resultado)
        payload = (
            payload_json
            if payload_json is not None
            else adapter.serializar(resultado)
        )
        agora = datetime.now(UTC)
        return RegistroResultado(
            resultado=resultado,
            ticker=(
                ticker or getattr(resultado, "ticker", "")
            ).strip().upper(),
            tipo_analise=meta.tipo_analise,
            perfil=meta.perfil,
            versao_algoritmo=meta.versao_algoritmo,
            schema_version=meta.schema_version,
            status=status or meta.status,
            origem=origem,
            data_referencia=meta.data_referencia,
            fingerprint_entradas=meta.fingerprint_entradas,
            execucao_id=meta.execucao_id,
            created_at=created_at or meta.created_at or agora,
            executado_em=executado_em or meta.executado_em or meta.created_at,
            snapshot_hash=snapshot_hash,
            payload_json=payload,
            preco_referencia=meta.preco_referencia,
        )

    def serializar_para_tipo(
        self: AnalyticsCodec,
        tipo_analise: str,
        payload_json: str,
    ) -> RegistroResultado:
        """Decodifica um payload legado preservando o texto original."""
        adapter = self.adapter_por_tipo(tipo_analise)
        try:
            resultado = adapter.decodificar(payload_json)
        except (
            KeyError,
            TypeError,
            ValueError,
        ) as exc:
            raise PersistenceValidationError(
                f"Payload inválido para {tipo_analise}: {exc}"
            ) from exc
        return self.registro_de_resultado(
            resultado,
            origem=ORIGEM_IMPORTADO,
            payload_json=payload_json,
        )

    def decodificar_payload(
        self: AnalyticsCodec,
        tipo_analise: str,
        payload_json: str,
    ) -> object:
        """Decodifica o payload usando o adaptador do tipo de análise."""
        return self.adapter_por_tipo(tipo_analise).decodificar(payload_json)

    def _validar_sem_float(self: AnalyticsCodec, valor: object) -> None:
        """Rejeita valores ``float`` em qualquer ponto do payload do motor."""
        if isinstance(valor, float):
            raise PersistenceDecimalError(
                "Valor float não é permitido em resultado analítico"
            )
        if isinstance(valor, dict):
            for item in valor.values():
                self._validar_sem_float(item)
        elif isinstance(valor, (list, tuple, set, frozenset)):
            for item in valor:
                self._validar_sem_float(item)


__all__ = [
    "AnalyticsCodec",
    "GrahamBuffettAdapter",
    "GrahamBuffettSimplificadoAdapter",
    "MetaResultado",
    "hash_snapshot",
    "payload_snapshot_json",
    "snapshot_com_hash",
    "snapshot_de_payload",
]
