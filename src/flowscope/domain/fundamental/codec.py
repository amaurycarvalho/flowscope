"""Codec JSON versionado do resultado da avaliação fundamentalista."""

import json
from collections.abc import Mapping

from flowscope.domain.fundamental.codec_codificacao import _encode_typed
from flowscope.domain.fundamental.codec_decodificacao import _decode_typed
from flowscope.domain.fundamental.models import ResultadoAvaliacao

CODEC_SCHEMA_VERSION = 1


def resultado_para_dict(resultado: ResultadoAvaliacao) -> dict[str, object]:
    """Retorna um resultado em dicionário JSON preservando tipos."""
    return _encode_typed(ResultadoAvaliacao, resultado)  # type: ignore[return-value]

def resultado_de_dict(dados: Mapping[str, object]) -> ResultadoAvaliacao:
    """Reconstrói um resultado a partir do dicionário JSON."""
    if not isinstance(dados, Mapping):
        raise TypeError("Dicionário do resultado inválido")
    return _decode_typed(ResultadoAvaliacao, dict(dados))  # type: ignore[return-value]

def serializar_resultado(resultado: ResultadoAvaliacao) -> str:
    """Serializa o resultado em JSON determinístico."""
    return json.dumps(
        resultado_para_dict(resultado),
        ensure_ascii=False,
        sort_keys=True,
    )

def desserializar_resultado(texto: str) -> ResultadoAvaliacao:
    """Lê o resultado de uma linha/texto JSON."""
    return resultado_de_dict(json.loads(texto))

avaliacao_para_dict = resultado_para_dict
avaliacao_de_dict = resultado_de_dict
