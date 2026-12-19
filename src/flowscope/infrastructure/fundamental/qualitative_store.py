"""Store JSON de avaliações qualitativas estruturadas por ticker."""

import json
import logging
from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flowscope.application.fundamental.qualitative import (
    QualitativeEvaluationProvider,
)
from flowscope.domain.fundamental.qualitative import (
    AvaliacaoQualitativaIA,
    EvidenciaQualitativa,
)

logger = logging.getLogger("flowscope")

DIRETORIO_QUALITATIVAS = "fundamental-qualitative"


def _decimal(valor: object) -> Decimal | None:
    if valor is None:
        return None
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None


def _data(valor: object) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def _evidencias(dados: object) -> tuple[EvidenciaQualitativa, ...]:
    if not isinstance(dados, list):
        return ()
    return tuple(
        EvidenciaQualitativa(
            id_fonte=str(item.get("id_fonte", "")),
            fonte=str(item.get("fonte", "")),
            trecho=str(item.get("trecho", "")),
            data=_data(item.get("data")),
        )
        for item in dados
        if isinstance(item, Mapping)
    )


def _avaliacao_de_dict(dados: Mapping) -> AvaliacaoQualitativaIA:
    return AvaliacaoQualitativaIA(
        criterio=str(dados.get("criterio", "")),
        conclusao=str(dados.get("conclusao", "")),
        evidencias=_evidencias(dados.get("evidencias")),
        fontes=tuple(str(f) for f in (dados.get("fontes") or [])),
        data_referencia=_data(dados.get("data_referencia")),
        premissas=tuple(str(p) for p in (dados.get("premissas") or [])),
        confianca=_decimal(dados.get("confianca")),
        limitacoes=tuple(str(l) for l in (dados.get("limitacoes") or [])),
        modelo=str(dados.get("modelo", "")),
        prompt_version=str(dados.get("prompt_version", "")),
        valor_rubrica=_decimal(dados.get("valor_rubrica")),
        recomendacao=dados.get("recomendacao"),
        contraditoria=bool(dados.get("contraditoria", False)),
        valido_ate=_data(dados.get("valido_ate")),
    )


class JsonQualitativeEvaluationStore(QualitativeEvaluationProvider):
    """Lê avaliações qualitativas validadas de arquivos JSON por ticker."""

    def __init__(self: "JsonQualitativeEvaluationStore", cache_dir: Path) -> None:
        """Inicializa o store no diretório de cache informado."""
        self._dir = Path(cache_dir) / DIRETORIO_QUALITATIVAS

    def _carregar(self: "JsonQualitativeEvaluationStore", ticker: str) -> dict:
        caminho = self._dir / f"{ticker.strip().upper()}.json"
        if not caminho.exists():
            return {}
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logger.warning("Avaliações qualitativas inválidas: %s", caminho)
            return {}
        return dados if isinstance(dados, dict) else {}

    def obter_avaliacao(
        self: "JsonQualitativeEvaluationStore", ticker: str, criterio: str
    ) -> AvaliacaoQualitativaIA | None:
        """Retorna a avaliação do critério, ou ``None`` sem registro."""
        dados = self._carregar(ticker).get("avaliacoes", {})
        if not isinstance(dados, Mapping):
            return None
        item = dados.get(criterio)
        if not isinstance(item, Mapping):
            return None
        return _avaliacao_de_dict(item)
