"""Fachada dos parsers JSON do mapa mental."""

from flowscope.application.mapa_mental.parser_base import extrair_json
from flowscope.application.mapa_mental.parser_investigacao import (
    parse_perguntas,
    parse_respostas,
    parse_triagem,
    unidades_de_respostas,
)
from flowscope.application.mapa_mental.parser_lote import (
    parse_perguntas_lote,
    parse_respostas_lote,
)
from flowscope.application.mapa_mental.parser_mapa import parse_consolidado

__all__ = [
    "extrair_json",
    "parse_consolidado",
    "parse_perguntas",
    "parse_perguntas_lote",
    "parse_respostas",
    "parse_respostas_lote",
    "parse_triagem",
    "unidades_de_respostas",
]
