"""Matriz decimal dos resultados dos motores analíticos e codec central.

Os campos promovidos para colunas tipadas e os campos mantidos no payload
versionado são classificados por uso a jusante. Valores usados em comparação
direta de persistência usam ``INTEGER`` escalado; derivados de precisão
variável e metadados/apresentação permanecem como texto decimal canônico exato
no payload versionado. Toda conversão passa pelo componente central de
``decimals.py`` e ``float`` é rejeitado.
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.decimal_inventory import (
    DecimalCodec,
    DecimalInventory,
)
from flowscope.infrastructure.persistence.decimal_spec import (
    DecimalFieldSpec,
    DecimalStrategy,
)

#: Tabela dos resultados persistidos.
TABLE_RESULTADO = "analise_resultado"

#: Tabela conceitual dos campos decimais mantidos no payload do resultado.
TABLE_PAYLOAD = "analise_resultado_payload"

#: Tabela dos snapshots analíticos imutáveis.
TABLE_SNAPSHOT = "snapshot_analitico"

#: Campo promovido para coluna escalada no resultado.
RESULTADO_PROMOTED_FIELDS: tuple[str, ...] = ("preco_referencia",)


def _scaled(
    field: str,
    *,
    source: str,
    unit: str,
    scale: int,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    negative_allowed: bool,
    operations: tuple[str, ...],
    table: str = TABLE_RESULTADO,
) -> DecimalFieldSpec:
    """Monta uma entrada escalada da matriz analítica."""
    return DecimalFieldSpec(
        table=table,
        field=field,
        source=source,
        unit=unit,
        strategy=DecimalStrategy.INTEGER_SCALED,
        scale=scale,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=negative_allowed,
        rounding_policy="none",
    )


def _textual(
    field: str,
    *,
    source: str,
    unit: str,
    precision: str,
    min_magnitude: str,
    max_magnitude: str,
    negative_allowed: bool,
    operations: tuple[str, ...],
    table: str = TABLE_PAYLOAD,
) -> DecimalFieldSpec:
    """Monta uma entrada de texto decimal canônico da matriz analítica."""
    return DecimalFieldSpec(
        table=table,
        field=field,
        source=source,
        unit=unit,
        strategy=DecimalStrategy.TEXT_CANONICAL,
        scale=None,
        precision=precision,
        min_magnitude=min_magnitude,
        max_magnitude=max_magnitude,
        operations=operations,
        negative_allowed=negative_allowed,
        preserve_literal=False,
        rounding_policy="none",
    )


#: Campos decimais dos resultados legados e das propostas técnica/relativa.
ANALYTICS_DECIMAL_FIELDS: tuple[DecimalFieldSpec, ...] = (
    _scaled(
        "preco_referencia",
        source="FUNDAMENTOS/MOTORES_ANALITICOS",
        unit="BRL",
        scale=2,
        precision="2 casas (escala de preço da B3)",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        negative_allowed=False,
        operations=("comparacao", "deteccao_causa"),
    ),
    _textual(
        "entradas",
        source="MOTORES_ANALITICOS",
        unit="múltiplas (BRL, razão, fração, quantidade)",
        precision="variável (Decimal exato do motor)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("hash", "comparacao"),
    ),
    _textual(
        "peso",
        source="GB/GRAHAM-BUFFETT/SIMPLIFICADO",
        unit="peso admitido pelo critério",
        precision="variável (Decimal)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("apresentacao",),
    ),
    _textual(
        "escore",
        source="GB/GRAHAM-BUFFETT/SIMPLIFICADO",
        unit="pontos",
        precision="variável (Decimal)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("apresentacao",),
    ),
    _textual(
        "pontuacao",
        source="GB/GRAHAM-BUFFETT/SIMPLIFICADO",
        unit="pontos",
        precision="variável (Decimal)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("apresentacao",),
    ),
    _textual(
        "cobertura",
        source="GB/GRAHAM-BUFFETT/SIMPLIFICADO",
        unit="fração",
        precision="variável (Decimal)",
        min_magnitude="0",
        max_magnitude="1",
        negative_allowed=False,
        operations=("apresentacao",),
    ),
    _textual(
        "valor_normalizado",
        source="GB/GRAHAM-BUFFETT/SIMPLIFICADO",
        unit="múltiplas (unidade da evidência)",
        precision="variável (Decimal)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("apresentacao",),
    ),
    _textual(
        "indicadores_sma_20",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_sma_50",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_sma_200",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0.01",
        max_magnitude="208639.00",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_rsi_14",
        source="ANALISE_TECNICA",
        unit="pontos (0-100)",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_macd",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_macd_sinal",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_macd_histograma",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_atr_14",
        source="ANALISE_TECNICA",
        unit="BRL",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0",
        max_magnitude="ver payload da execução",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_volume_medio_20",
        source="ANALISE_TECNICA",
        unit="quantidade",
        precision="variável (Decimal quantizado pelo motor técnico)",
        min_magnitude="0",
        max_magnitude="ver payload da execução",
        negative_allowed=False,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "qualidade_pontuacao",
        source="AVALIACAO_RELATIVA",
        unit="percentil (0-100)",
        precision="variável (Decimal do motor relativo)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
    _textual(
        "qualidade_cobertura",
        source="AVALIACAO_RELATIVA",
        unit="fração",
        precision="variável (Decimal do motor relativo)",
        min_magnitude="0",
        max_magnitude="1",
        negative_allowed=False,
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
    _textual(
        "preco_pontuacao",
        source="AVALIACAO_RELATIVA",
        unit="percentil (0-100)",
        precision="variável (Decimal do motor relativo)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
    _textual(
        "preco_cobertura",
        source="AVALIACAO_RELATIVA",
        unit="fração",
        precision="variável (Decimal do motor relativo)",
        min_magnitude="0",
        max_magnitude="1",
        negative_allowed=False,
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
    _textual(
        "percentil_indicador",
        source="AVALIACAO_RELATIVA",
        unit="percentil (0-100)",
        precision="variável (Decimal do motor relativo)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("comparacao", "ordenacao", "apresentacao"),
    ),
    _textual(
        "peso_indicador",
        source="AVALIACAO_RELATIVA",
        unit="peso relativo",
        precision="variável (Decimal)",
        min_magnitude="0",
        max_magnitude="100",
        negative_allowed=False,
        operations=("calculo", "apresentacao"),
    ),
    _textual(
        "valor_indicador",
        source="AVALIACAO_RELATIVA",
        unit="múltiplas (BRL, razão, fração, quantidade)",
        precision="variável (Decimal exato da fonte)",
        min_magnitude="ver payload da execução",
        max_magnitude="ver payload da execução",
        negative_allowed=True,
        operations=("calculo", "comparacao", "apresentacao"),
    ),
    _textual(
        "indicadores_brutos",
        source="AVALIACAO_RELATIVA",
        unit="múltiplas (BRL, razão, fração, quantidade)",
        precision="variável (Decimal exato da fonte)",
        min_magnitude="ver payload do snapshot",
        max_magnitude="ver payload do snapshot",
        negative_allowed=True,
        operations=("calculo", "comparacao"),
        table=TABLE_SNAPSHOT,
    ),
)


def default_analytics_inventory() -> DecimalInventory:
    """Cria um inventário novo com a matriz decimal analítica."""
    inventory = DecimalInventory()
    for spec in ANALYTICS_DECIMAL_FIELDS:
        inventory.register(spec)
    return inventory


def analytics_codec(
    inventory: DecimalInventory | None = None,
) -> DecimalCodec:
    """Retorna o codec central ligado à matriz decimal analítica."""
    return DecimalCodec(inventory or default_analytics_inventory())


__all__ = [
    "ANALYTICS_DECIMAL_FIELDS",
    "RESULTADO_PROMOTED_FIELDS",
    "TABLE_PAYLOAD",
    "TABLE_RESULTADO",
    "TABLE_SNAPSHOT",
    "analytics_codec",
    "default_analytics_inventory",
]
