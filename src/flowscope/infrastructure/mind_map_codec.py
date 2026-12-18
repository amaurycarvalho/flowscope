"""Serialização e reconstrução da raiz JSON do mapa mental por ticker."""

from __future__ import annotations

import logging
from pathlib import Path

from flowscope.domain.mapa_mental import SCHEMA_VERSION_MAPA, MapaMental
from flowscope.infrastructure.mind_map_codec_base import (
    _lista_de_dicts,
    _lista_textos,
    _texto,
)
from flowscope.infrastructure.mind_map_codec_itens import (
    _elemento_de_dict,
    _elemento_para_dict,
    _evolucao_de_dict,
    _evolucao_para_dict,
    _fontes_de_dict,
    _fontes_para_dict,
    _relacao_de_dict,
    _relacao_para_dict,
    _triagem_para_dict,
    _triagens_de_dict,
    _unidade_de_dict,
    _unidade_para_dict,
)

logger = logging.getLogger("flowscope")


def _mapa_para_dict(mapa: MapaMental) -> dict:
    """Serializa o mapa mental completo no schema atual."""
    return {
        "schema_version": SCHEMA_VERSION_MAPA,
        "prompt_version": mapa.prompt_version,
        "modelo": mapa.modelo,
        "ticker": mapa.ticker,
        "criado_em": mapa.criado_em,
        "atualizado_em": mapa.atualizado_em,
        "fontes": _fontes_para_dict(mapa.fontes),
        "triagem_noticias": {
            item.hash_noticia: _triagem_para_dict(item)
            for item in mapa.triagem_noticias
        },
        "investigacao": [
            _unidade_para_dict(item) for item in mapa.investigacao
        ],
        "mapa": {
            "elementos": [
                _elemento_para_dict(item) for item in mapa.elementos
            ],
            "relacoes": [_relacao_para_dict(item) for item in mapa.relacoes],
            "questoes_abertas": list(mapa.questoes_abertas),
            "evolucao": [_evolucao_para_dict(item) for item in mapa.evolucao],
        },
    }


def _corpo_mapa(dados: dict) -> dict:
    """Extrai o bloco ``mapa`` tolerando ausência."""
    corpo = dados.get("mapa")
    return corpo if isinstance(corpo, dict) else {}


def _mapa_de_dict(dados: object, caminho: Path) -> MapaMental | None:
    """Reconstrói e valida o mapa, retornando ``None`` quando corrompido."""
    if not isinstance(dados, dict):
        logger.warning("Mapa mental corrompido: %s", caminho)
        return None
    versao = dados.get("schema_version")
    ticker = _texto(dados.get("ticker")).strip()
    if versao != SCHEMA_VERSION_MAPA or not ticker:
        logger.warning("Mapa mental inválido ou schema desconhecido: %s", caminho)
        return None
    corpo = _corpo_mapa(dados)
    return MapaMental(
        ticker=ticker.upper(),
        schema_version=SCHEMA_VERSION_MAPA,
        prompt_version=_texto(dados.get("prompt_version")) or "1",
        modelo=_texto(dados.get("modelo")),
        criado_em=_texto(dados.get("criado_em")),
        atualizado_em=_texto(dados.get("atualizado_em")),
        fontes=_fontes_de_dict(dados.get("fontes")),
        triagem_noticias=_triagens_de_dict(dados.get("triagem_noticias")),
        investigacao=_lista_de_dicts(
            dados.get("investigacao"), _unidade_de_dict
        ),
        elementos=_lista_de_dicts(
            corpo.get("elementos"), _elemento_de_dict
        ),
        relacoes=_lista_de_dicts(
            corpo.get("relacoes"), _relacao_de_dict
        ),
        questoes_abertas=_lista_textos(corpo.get("questoes_abertas")),
        evolucao=_lista_de_dicts(
            corpo.get("evolucao"), _evolucao_de_dict
        ),
    )
